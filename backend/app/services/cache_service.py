"""Cache service integrating CacheManager (FIFO/LRU/LFU) with MongoRepository."""

from __future__ import annotations

from collections import deque
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timezone
from threading import RLock
from time import perf_counter
from typing import Any, Optional

from app.cache import CacheManager
from app.interfaces import mongo_repository
from app.schemas.cache import (
    CacheEntryInfo,
    CacheEvent,
    CacheLogEntry,
    CacheSimulationPolicyResult,
    CacheSimulationResponse,
    CacheSimulationStepState,
    CacheSimulationTraceStep,
    CacheStats,
)
from app.schemas.resource import Resource, ResourceResponse

_MISSING = object()


@dataclass
class _EntryMeta:
    """Internal per-key metadata tracked for Cache Intelligence telemetry."""

    key: str
    title: str
    frequency: int
    inserted_order: int
    recency_seq: int
    last_accessed: str


def _current_time_label() -> str:
    """Return a short HH:MM:SS timestamp string for live UI telemetry."""
    return datetime.now(timezone.utc).strftime("%H:%M:%S")


def _insert_on_miss(manager: CacheManager, key: str, value: Any) -> Optional[str]:
    """Record a miss in ``manager``, insert ``value``, and return any evicted key."""
    before_keys = {str(k) for k in manager.keys()}
    _ = manager.get(key, _MISSING)
    manager.put(key, value)
    after_keys = {str(k) for k in manager.keys()}
    return next(iter(before_keys - after_keys), None)


def _build_entries_snapshot(
    policy: str,
    capacity: int,
    keys: list[Any],
    meta_map: dict[str, _EntryMeta],
) -> list[CacheEntryInfo]:
    """Project active cache keys into frontend-ordered ``CacheEntryInfo`` items."""
    str_keys = [str(k) for k in keys]
    is_full = len(str_keys) >= capacity

    if policy == "LRU":
        # CacheManager/LRUCache returns LRU->MRU; UI expects MRU at index 0.
        ordered_keys = list(reversed(str_keys))
        return [
            _to_entry_info(
                key=key,
                meta=meta_map.get(key),
                recency_rank=idx + 1,
                next_to_evict=is_full and idx == len(ordered_keys) - 1,
            )
            for idx, key in enumerate(ordered_keys)
        ]

    if policy == "LFU":
        victim_key = (
            min(
                str_keys,
                key=lambda k: (
                    meta_map[k].frequency if k in meta_map else 1,
                    meta_map[k].recency_seq if k in meta_map else 0,
                ),
            )
            if str_keys
            else None
        )
        ordered_keys = sorted(
            str_keys,
            key=lambda k: (
                -(meta_map[k].frequency if k in meta_map else 1),
                -(meta_map[k].recency_seq if k in meta_map else 0),
            ),
        )
        return [
            _to_entry_info(
                key=key,
                meta=meta_map.get(key),
                rank=idx + 1,
                next_to_evict=is_full and key == victim_key,
            )
            for idx, key in enumerate(ordered_keys)
        ]

    # FIFO: oldest inserted item is at index 0 and evicted first.
    return [
        _to_entry_info(
            key=key,
            meta=meta_map.get(key),
            position=idx + 1,
            next_to_evict=is_full and idx == 0,
        )
        for idx, key in enumerate(str_keys)
    ]


def _to_entry_info(
    *,
    key: str,
    meta: _EntryMeta | None,
    position: int | None = None,
    recency_rank: int | None = None,
    rank: int | None = None,
    next_to_evict: bool = False,
) -> CacheEntryInfo:
    """Build a ``CacheEntryInfo`` from tracked entry metadata."""
    return CacheEntryInfo(
        key=key,
        title=meta.title if meta else key,
        frequency=meta.frequency if meta else 1,
        insertedOrder=meta.inserted_order if meta else 0,
        recencyRank=recency_rank,
        position=position,
        rank=rank,
        nextToEvict=next_to_evict,
        lastAccessed=meta.last_accessed if meta else "",
    )


class CacheService:
    """Coordinates ``CacheManager`` (FIFO/LRU/LFU) with MongoDB resources."""

    def __init__(
        self,
        *,
        cache_manager: CacheManager | None = None,
        repository: Any = mongo_repository,
        default_policy: str = "LRU",
        default_capacity: int = 4,
        max_logs: int = 40,
    ) -> None:
        self._lock = RLock()
        self._manager: CacheManager = (
            cache_manager
            if cache_manager is not None
            else CacheManager(algorithm=default_policy, capacity=default_capacity)
        )
        self._repository = repository
        self._entries_meta: dict[str, _EntryMeta] = {}
        self._id_to_cache_key: dict[str, str] = {}
        self._logs: deque[CacheLogEntry] = deque(maxlen=max_logs)
        self._step_counter: int = 0
        self._total_latency_ms: float = 0.0
        self._latency_samples: int = 0

    @property
    def manager(self) -> CacheManager:
        """Return the underlying ``CacheManager`` instance."""
        return self._manager

    def _clear_telemetry(self) -> None:
        """Reset UI telemetry state when cache contents are cleared or replaced."""
        self._entries_meta.clear()
        self._id_to_cache_key.clear()
        self._logs.clear()
        self._step_counter = 0
        self._total_latency_ms = 0.0
        self._latency_samples = 0

    def _drop_key_aliases(self, cache_key: str) -> None:
        """Remove metadata and ID aliases pointing to an evicted/deleted key."""
        self._entries_meta.pop(cache_key, None)
        stale_aliases = [
            alias for alias, target in self._id_to_cache_key.items() if target == cache_key
        ]
        for alias in stale_aliases:
            del self._id_to_cache_key[alias]

    def _record_access_event(
        self,
        *,
        key: str,
        title: str,
        policy: str,
        status: str,
        evicted_key: Optional[str],
        latency_ms: float,
        timestamp: str,
    ) -> CacheEvent:
        """Record latency and event log entry for a cache access."""
        self._total_latency_ms += latency_ms
        self._latency_samples += 1

        event = CacheEvent(
            step=self._step_counter,
            key=key,
            title=title,
            policy=policy,  # type: ignore[arg-type]
            status=status,  # type: ignore[arg-type]
            evictedKey=evicted_key,
            latencyMs=latency_ms,
            timestamp=timestamp,
        )
        self._logs.appendleft(
            CacheLogEntry(
                step=self._step_counter,
                key=key,
                title=title,
                status=status,  # type: ignore[arg-type]
                evictedKey=evicted_key,
                policy=policy,  # type: ignore[arg-type]
                latencyMs=latency_ms,
                timestamp=timestamp,
            )
        )
        return event

    def access_resource(self, id_or_key: str) -> Optional[ResourceResponse]:
        """Fetch a resource by ObjectId or ``cacheKey`` through the active cache.

        Returns ``None`` when the resource does not exist in MongoDB.
        """
        if not isinstance(id_or_key, str) or not id_or_key.strip():
            return None

        lookup = id_or_key.strip()
        with self._lock:
            t0 = perf_counter()
            now_label = _current_time_label()
            policy = self._manager.algorithm
            canonical_key = self._id_to_cache_key.get(lookup, lookup)

            if canonical_key in self._manager:
                cached = self._manager.get(canonical_key)
                cached["accessCount"] = int(cached.get("accessCount", 0)) + 1
                resource_dict = deepcopy(cached)

                if resource_dict.get("id"):
                    self._repository.update_resource(
                        str(resource_dict["id"]),
                        {"accessCount": resource_dict["accessCount"]},
                    )

                self._step_counter += 1
                meta = self._entries_meta.get(canonical_key)
                if meta is None:
                    meta = _EntryMeta(
                        key=canonical_key,
                        title=str(resource_dict.get("title") or canonical_key),
                        frequency=1,
                        inserted_order=self._step_counter,
                        recency_seq=self._step_counter,
                        last_accessed=now_label,
                    )
                    self._entries_meta[canonical_key] = meta
                else:
                    meta.frequency += 1
                    meta.recency_seq = self._step_counter
                    meta.last_accessed = now_label

                latency_ms = round(max(0.01, (perf_counter() - t0) * 1000.0), 3)
                event = self._record_access_event(
                    key=canonical_key,
                    title=meta.title,
                    policy=policy,
                    status="HIT",
                    evicted_key=None,
                    latency_ms=latency_ms,
                    timestamp=now_label,
                )
                return ResourceResponse(
                    resource=Resource(**resource_dict),
                    cacheEvent=event,
                )

            # Cache miss: fetch from MongoDB via the repository adapter.
            fetched = self._repository.get_resource(lookup)
            if fetched is None:
                return None

            resource_dict = deepcopy(fetched)
            canonical_key = str(resource_dict.get("cacheKey") or resource_dict["id"])
            if resource_dict.get("id"):
                self._id_to_cache_key[str(resource_dict["id"])] = canonical_key
            self._id_to_cache_key[canonical_key] = canonical_key

            resource_dict["accessCount"] = int(resource_dict.get("accessCount", 0)) + 1
            if resource_dict.get("id"):
                self._repository.update_resource(
                    str(resource_dict["id"]),
                    {"accessCount": resource_dict["accessCount"]},
                )

            # Record a miss in CacheManager when not already cached under canonical_key.
            if canonical_key in self._manager:
                cached = self._manager.get(canonical_key)
                cached["accessCount"] = resource_dict["accessCount"]
                status = "HIT"
                evicted_key = None
            else:
                evicted_key = _insert_on_miss(
                    self._manager, canonical_key, deepcopy(resource_dict)
                )
                if evicted_key is not None:
                    self._drop_key_aliases(evicted_key)
                status = "MISS"

            self._step_counter += 1
            title = str(resource_dict.get("title") or canonical_key)
            if status == "HIT" and canonical_key in self._entries_meta:
                meta = self._entries_meta[canonical_key]
                meta.frequency += 1
                meta.recency_seq = self._step_counter
                meta.last_accessed = now_label
            else:
                self._entries_meta[canonical_key] = _EntryMeta(
                    key=canonical_key,
                    title=title,
                    frequency=1,
                    inserted_order=self._step_counter,
                    recency_seq=self._step_counter,
                    last_accessed=now_label,
                )

            latency_ms = round(max(0.01, (perf_counter() - t0) * 1000.0), 3)
            event = self._record_access_event(
                key=canonical_key,
                title=title,
                policy=policy,
                status=status,
                evicted_key=evicted_key,
                latency_ms=latency_ms,
                timestamp=now_label,
            )
            return ResourceResponse(
                resource=Resource(**resource_dict),
                cacheEvent=event,
            )

    def get_stats(self) -> CacheStats:
        """Return current cache metrics, ordered entries, and recent logs."""
        with self._lock:
            raw = self._manager.get_stats()
            hit_rate_pct = round(float(raw["hit_rate"]) * 100.0, 2)
            avg_latency = (
                round(self._total_latency_ms / self._latency_samples, 3)
                if self._latency_samples > 0
                else 0.0
            )
            entries = _build_entries_snapshot(
                raw["algorithm"],
                raw["capacity"],
                self._manager.keys(),
                self._entries_meta,
            )
            return CacheStats(
                policy=raw["algorithm"],
                capacity=raw["capacity"],
                hits=raw["hits"],
                misses=raw["misses"],
                hitRate=hit_rate_pct,
                evictions=raw["evictions"],
                avgLatencyMs=avg_latency,
                entries=entries,
                recentLogs=list(self._logs),
                source="live",
            )

    def set_policy(
        self,
        policy: str,
        capacity: Optional[int] = None,
    ) -> CacheStats:
        """Switch the active cache replacement policy and optionally capacity."""
        with self._lock:
            self._manager.switch_algorithm(
                policy,
                capacity=capacity,
                preserve_entries=False,
            )
            self._clear_telemetry()
            return self.get_stats()

    def set_capacity(
        self,
        capacity: int,
        *,
        preserve_entries: bool = False,
    ) -> CacheStats:
        """Change the active cache capacity."""
        with self._lock:
            self._manager.set_capacity(capacity, preserve_entries=preserve_entries)
            if not preserve_entries:
                self._clear_telemetry()
            else:
                active_keys = {str(k) for k in self._manager.keys()}
                for stale_key in list(self._entries_meta.keys()):
                    if stale_key not in active_keys:
                        self._drop_key_aliases(stale_key)
            return self.get_stats()

    def reset_cache(self, capacity: Optional[int] = None) -> CacheStats:
        """Clear all cached entries, counters, and telemetry logs."""
        with self._lock:
            if capacity is not None:
                self._manager.set_capacity(capacity, preserve_entries=False)
            else:
                self._manager.clear()
            self._clear_telemetry()
            return self.get_stats()

    def invalidate_resource(self, id_or_key: str) -> bool:
        """Remove a resource from the active cache if present."""
        if not isinstance(id_or_key, str) or not id_or_key.strip():
            return False
        with self._lock:
            canonical_key = self._id_to_cache_key.get(id_or_key.strip(), id_or_key.strip())
            removed = self._manager.delete(canonical_key)
            self._drop_key_aliases(canonical_key)
            return removed

    def simulate_sequence(
        self,
        sequence: list[str],
        capacity: int,
        policies: Optional[list[str]] = None,
    ) -> CacheSimulationResponse:
        """Simulate an access sequence across policies without mutating live cache."""
        target_policies = policies or ["FIFO", "LRU", "LFU"]
        results: dict[str, CacheSimulationPolicyResult] = {}

        for policy_name in target_policies:
            sim_manager = CacheManager(algorithm=policy_name, capacity=capacity)
            sim_meta: dict[str, _EntryMeta] = {}
            trace: list[CacheSimulationTraceStep] = []
            now_label = _current_time_label()
            t_start = perf_counter()

            for step_idx, raw_key in enumerate(sequence, start=1):
                key = str(raw_key)
                if key in sim_manager:
                    _ = sim_manager.get(key)
                    status = "HIT"
                    evicted_key = None
                    meta = sim_meta[key]
                    meta.frequency += 1
                    meta.recency_seq = step_idx
                    meta.last_accessed = now_label
                else:
                    evicted_key = _insert_on_miss(sim_manager, key, key)
                    if evicted_key is not None:
                        sim_meta.pop(evicted_key, None)
                    status = "MISS"
                    sim_meta[key] = _EntryMeta(
                        key=key,
                        title=key,
                        frequency=1,
                        inserted_order=step_idx,
                        recency_seq=step_idx,
                        last_accessed=now_label,
                    )

                snapshot = _build_entries_snapshot(
                    policy_name,
                    capacity,
                    sim_manager.keys(),
                    sim_meta,
                )
                trace.append(
                    CacheSimulationTraceStep(
                        step=step_idx,
                        key=key,
                        status=status,  # type: ignore[arg-type]
                        evicted=evicted_key,
                        state=[
                            CacheSimulationStepState(
                                key=entry.key,
                                frequency=entry.frequency,
                                nextToEvict=entry.nextToEvict,
                            )
                            for entry in snapshot
                        ],
                    )
                )

            elapsed_ms = round(max(0.001, (perf_counter() - t_start) * 1000.0), 3)
            stats = sim_manager.get_stats()
            final_entries = _build_entries_snapshot(
                policy_name,
                capacity,
                sim_manager.keys(),
                sim_meta,
            )
            results[policy_name] = CacheSimulationPolicyResult(
                hits=stats["hits"],
                misses=stats["misses"],
                hitRate=round(float(stats["hit_rate"]) * 100.0, 2),
                evictions=stats["evictions"],
                executionTimeMs=elapsed_ms,
                finalEntries=final_entries,
                trace=trace,
            )

        return CacheSimulationResponse(
            capacity=capacity,
            totalRequests=len(sequence),
            results=results,
        )

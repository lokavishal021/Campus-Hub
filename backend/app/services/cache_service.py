"""Cache service integrating CacheManager (FIFO/LRU/LFU) with MongoRepository."""

from __future__ import annotations

from collections import deque
from collections.abc import Iterator
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime, timezone
from math import ceil
from threading import RLock
from time import perf_counter
from typing import Any, Optional

from pymongo.errors import PyMongoError

from app.cache import CacheManager
from app.interfaces import mongo_repository
from app.schemas.cache import (
    CacheAllStats,
    CacheEntryInfo,
    CacheEvent,
    CacheLogEntry,
    CacheSimulationPolicyResult,
    CacheSimulationResponse,
    CacheSimulationStepState,
    CacheSimulationTraceStep,
    CacheStats,
    MemoryPolicyOutcome,
    MemoryPressureState,
)
from app.schemas.resource import Resource, ResourceResponse

_MISSING = object()
_POLICIES = ("FIFO", "LRU", "LFU")

_MEM_BASE_RUNTIME_MB = 2.0
_MEM_RECORD_FOOTPRINT_MB = 0.02
_MEM_CHUNK_SIZE = 250
_MEM_CHUNK_BUFFER_ENTRY_MB = 0.005
_MEM_CACHE_SLOT_MB = 0.25
_MEMORY_LIMIT_ERROR = "Memory Limit Exceeded — Unable to process workload without optimization."


def _iter_memory_workload_chunks(
    dataset_size: int,
    pool_size: int,
    chunk_size: int = _MEM_CHUNK_SIZE,
    seed: int = 7107,
) -> Iterator[list[str]]:
    """Yield deterministic resource-key chunks without materializing the full workload in RAM."""
    rng_state = seed & 0xFFFFFFFF
    hot_split = max(2, pool_size // 4)
    mid_span = max(2, pool_size // 3)
    mid_end = min(pool_size, hot_split + mid_span)
    labels = [f"RES_{idx + 1:02d}" for idx in range(pool_size)]

    def next_u32() -> int:
        nonlocal rng_state
        rng_state = (rng_state * 1664525 + 1013904223) & 0xFFFFFFFF
        return rng_state

    chunk: list[str] = []
    for index in range(dataset_size):
        pos = index % 200
        roll = (next_u32() % 1000) / 1000.0
        draw = next_u32()

        if pos < 80:
            if roll < 0.82:
                key_idx = draw % hot_split
            else:
                key_idx = draw % pool_size
        elif pos < 140:
            if roll < 0.82 and mid_end > hot_split:
                key_idx = hot_split + (draw % (mid_end - hot_split))
            else:
                key_idx = draw % pool_size
        else:
            unit = draw / 4294967296.0
            key_idx = min(pool_size - 1, int((unit ** 2.2) * pool_size))

        chunk.append(labels[key_idx])
        if len(chunk) >= chunk_size:
            yield chunk
            chunk = []

    if chunk:
        yield chunk


@dataclass
class _EntryMeta:
    """Internal per-key metadata tracked for Cache Intelligence telemetry."""

    key: str
    title: str
    frequency: int
    inserted_order: int
    recency_seq: int
    last_accessed: str


@dataclass
class _PolicyEngineState:
    """Independent live state and telemetry preserved for a single cache policy."""

    manager: CacheManager
    entries_meta: dict[str, _EntryMeta] = field(default_factory=dict)
    id_to_cache_key: dict[str, str] = field(default_factory=dict)
    logs: deque[CacheLogEntry] = field(default_factory=lambda: deque(maxlen=40))
    step_counter: int = 0
    total_latency_ms: float = 0.0
    latency_samples: int = 0
    sequence: list[str] = field(default_factory=list)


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
    """Coordinates independent FIFO, LRU, and LFU ``CacheManager`` states with MongoDB."""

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
        self._repository = repository
        self._max_logs = max_logs

        if cache_manager is not None:
            active_policy = cache_manager.algorithm
            base_capacity = cache_manager.capacity
        else:
            active_policy = default_policy.strip().upper()
            if active_policy not in _POLICIES:
                # Let CacheManager raise the canonical ValueError for invalid policy.
                CacheManager(algorithm=default_policy, capacity=default_capacity)
            base_capacity = default_capacity

        self._active_policy: str = active_policy
        self._states: dict[str, _PolicyEngineState] = {
            pol: _PolicyEngineState(
                manager=(
                    cache_manager
                    if cache_manager is not None and pol == active_policy
                    else CacheManager(algorithm=pol, capacity=base_capacity)
                ),
                logs=deque(maxlen=max_logs),
            )
            for pol in _POLICIES
        }
        self._compared_sequence: list[str] = []
        self._memory_demo: MemoryPressureState = MemoryPressureState(source="live")

    @property
    def _active_state(self) -> _PolicyEngineState:
        """Return the state container for the currently selected policy."""
        return self._states[self._active_policy]

    @property
    def manager(self) -> CacheManager:
        """Return the ``CacheManager`` for the currently active policy."""
        return self._active_state.manager

    def _clear_state_telemetry(self, state: _PolicyEngineState) -> None:
        """Reset UI telemetry state for a single policy."""
        state.entries_meta.clear()
        state.id_to_cache_key.clear()
        state.logs.clear()
        state.step_counter = 0
        state.total_latency_ms = 0.0
        state.latency_samples = 0
        state.sequence.clear()

    def _drop_key_aliases(self, state: _PolicyEngineState, cache_key: str) -> None:
        """Remove metadata and ID aliases pointing to an evicted/deleted key."""
        state.entries_meta.pop(cache_key, None)
        stale_aliases = [
            alias
            for alias, target in state.id_to_cache_key.items()
            if target == cache_key
        ]
        for alias in stale_aliases:
            del state.id_to_cache_key[alias]

    def _record_access_event(
        self,
        state: _PolicyEngineState,
        *,
        key: str,
        title: str,
        policy: str,
        status: str,
        evicted_key: Optional[str],
        latency_ms: float,
        timestamp: str,
    ) -> CacheEvent:
        """Record latency, request sequence, and event log entry for a policy access."""
        state.total_latency_ms += latency_ms
        state.latency_samples += 1
        state.sequence.append(key)

        event = CacheEvent(
            step=state.step_counter,
            key=key,
            title=title,
            policy=policy,  # type: ignore[arg-type]
            status=status,  # type: ignore[arg-type]
            evictedKey=evicted_key,
            latencyMs=latency_ms,
            timestamp=timestamp,
        )
        state.logs.appendleft(
            CacheLogEntry(
                step=state.step_counter,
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

    def _build_stats(self, state: _PolicyEngineState) -> CacheStats:
        """Project a ``_PolicyEngineState`` into a ``CacheStats`` snapshot."""
        raw = state.manager.get_stats()
        hit_rate_pct = round(float(raw["hit_rate"]) * 100.0, 2)
        avg_latency = (
            round(state.total_latency_ms / state.latency_samples, 3)
            if state.latency_samples > 0
            else 0.0
        )
        entries = _build_entries_snapshot(
            raw["algorithm"],
            raw["capacity"],
            state.manager.keys(),
            state.entries_meta,
        )
        has_executed = (raw["hits"] + raw["misses"]) > 0
        return CacheStats(
            policy=raw["algorithm"],
            capacity=raw["capacity"],
            hits=raw["hits"],
            misses=raw["misses"],
            hitRate=hit_rate_pct,
            evictions=raw["evictions"],
            avgLatencyMs=avg_latency,
            entries=entries,
            recentLogs=list(state.logs),
            sequence=list(state.sequence),
            hasExecuted=has_executed,
            source="live",
        )

    def access_resource(self, id_or_key: str) -> Optional[ResourceResponse]:
        """Fetch a resource by ObjectId or ``cacheKey`` through the active policy's cache."""
        if not isinstance(id_or_key, str) or not id_or_key.strip():
            return None

        lookup = id_or_key.strip()
        with self._lock:
            state = self._active_state
            t0 = perf_counter()
            now_label = _current_time_label()
            policy = state.manager.algorithm
            canonical_key = state.id_to_cache_key.get(lookup, lookup)

            if canonical_key in state.manager:
                cached = state.manager.get(canonical_key)
                cached["accessCount"] = int(cached.get("accessCount", 0)) + 1
                resource_dict = deepcopy(cached)

                if resource_dict.get("id"):
                    self._repository.update_resource(
                        str(resource_dict["id"]),
                        {"accessCount": resource_dict["accessCount"]},
                    )

                state.step_counter += 1
                meta = state.entries_meta.get(canonical_key)
                if meta is None:
                    meta = _EntryMeta(
                        key=canonical_key,
                        title=str(resource_dict.get("title") or canonical_key),
                        frequency=1,
                        inserted_order=state.step_counter,
                        recency_seq=state.step_counter,
                        last_accessed=now_label,
                    )
                    state.entries_meta[canonical_key] = meta
                else:
                    meta.frequency += 1
                    meta.recency_seq = state.step_counter
                    meta.last_accessed = now_label

                latency_ms = round(max(0.01, (perf_counter() - t0) * 1000.0), 3)
                event = self._record_access_event(
                    state,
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
                state.id_to_cache_key[str(resource_dict["id"])] = canonical_key
            state.id_to_cache_key[canonical_key] = canonical_key

            resource_dict["accessCount"] = int(resource_dict.get("accessCount", 0)) + 1
            if resource_dict.get("id"):
                self._repository.update_resource(
                    str(resource_dict["id"]),
                    {"accessCount": resource_dict["accessCount"]},
                )

            if canonical_key in state.manager:
                cached = state.manager.get(canonical_key)
                cached["accessCount"] = resource_dict["accessCount"]
                status = "HIT"
                evicted_key = None
            else:
                evicted_key = _insert_on_miss(
                    state.manager, canonical_key, deepcopy(resource_dict)
                )
                if evicted_key is not None:
                    self._drop_key_aliases(state, evicted_key)
                status = "MISS"

            state.step_counter += 1
            title = str(resource_dict.get("title") or canonical_key)
            if status == "HIT" and canonical_key in state.entries_meta:
                meta = state.entries_meta[canonical_key]
                meta.frequency += 1
                meta.recency_seq = state.step_counter
                meta.last_accessed = now_label
            else:
                state.entries_meta[canonical_key] = _EntryMeta(
                    key=canonical_key,
                    title=title,
                    frequency=1,
                    inserted_order=state.step_counter,
                    recency_seq=state.step_counter,
                    last_accessed=now_label,
                )

            latency_ms = round(max(0.01, (perf_counter() - t0) * 1000.0), 3)
            event = self._record_access_event(
                state,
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
        """Return the active policy's cache metrics, ordered entries, and recent logs."""
        with self._lock:
            return self._build_stats(self._active_state)

    def get_all_stats(self) -> CacheAllStats:
        """Return preserved snapshots for FIFO, LRU, and LFU side by side."""
        with self._lock:
            return CacheAllStats(
                activePolicy=self._active_policy,  # type: ignore[arg-type]
                capacity=self._active_state.manager.capacity,
                policies={
                    pol: self._build_stats(self._states[pol]) for pol in _POLICIES
                },
                comparedSequence=list(self._compared_sequence),
                source="live",
            )

    def set_policy(
        self,
        policy: str,
        capacity: Optional[int] = None,
    ) -> CacheStats:
        """Switch the active cache policy while preserving all policies' previous results."""
        with self._lock:
            # Validate policy and optional capacity before mutating active state.
            normalized = policy.strip().upper() if isinstance(policy, str) else ""
            if normalized not in _POLICIES:
                CacheManager(algorithm=policy, capacity=capacity or 1)
            if capacity is not None:
                CacheManager(algorithm=normalized, capacity=capacity)

            target_state = self._states[normalized]
            if capacity is not None and capacity != target_state.manager.capacity:
                target_state.manager.set_capacity(capacity, preserve_entries=False)
                self._clear_state_telemetry(target_state)

            self._active_policy = normalized
            return self._build_stats(target_state)

    def set_capacity(
        self,
        capacity: int,
        *,
        preserve_entries: bool = False,
    ) -> CacheStats:
        """Change the active policy's cache capacity."""
        with self._lock:
            state = self._active_state
            state.manager.set_capacity(capacity, preserve_entries=preserve_entries)
            if not preserve_entries:
                self._clear_state_telemetry(state)
            else:
                active_keys = {str(k) for k in state.manager.keys()}
                for stale_key in list(state.entries_meta.keys()):
                    if stale_key not in active_keys:
                        self._drop_key_aliases(state, stale_key)
            return self._build_stats(state)

    def reset_cache(self, capacity: Optional[int] = None) -> CacheStats:
        """Clear cached entries, counters, and logs for the active policy only."""
        with self._lock:
            state = self._active_state
            if capacity is not None:
                state.manager.set_capacity(capacity, preserve_entries=False)
            else:
                state.manager.clear()
            self._clear_state_telemetry(state)
            return self._build_stats(state)

    def reset_all(self, capacity: Optional[int] = None) -> CacheAllStats:
        """Intentionally clear all three policy caches, counters, and logs."""
        with self._lock:
            if capacity is not None:
                CacheManager(algorithm="LRU", capacity=capacity)
            for pol in _POLICIES:
                state = self._states[pol]
                if capacity is not None:
                    state.manager.set_capacity(capacity, preserve_entries=False)
                else:
                    state.manager.clear()
                self._clear_state_telemetry(state)
            self._compared_sequence.clear()
            return self.get_all_stats()

    def compare_all(
        self,
        sequence: list[str],
        capacity: Optional[int] = None,
    ) -> CacheAllStats:
        """Execute FIFO, LRU, and LFU independently from empty caches on the same sequence."""
        with self._lock:
            target_capacity = (
                self._active_state.manager.capacity if capacity is None else capacity
            )
            CacheManager(algorithm="LRU", capacity=target_capacity)

            # Resolve resource metadata read-only once per unique key without altering DB counts.
            metadata_cache: dict[str, dict[str, Any]] = {}
            db_available = True
            for raw_key in sequence:
                lookup = str(raw_key).strip()
                if not lookup or lookup in metadata_cache or not db_available:
                    continue
                try:
                    fetched = self._repository.get_resource(lookup)
                except PyMongoError:
                    db_available = False
                    fetched = None
                if fetched is not None:
                    doc = deepcopy(fetched)
                    canonical = str(doc.get("cacheKey") or doc.get("id") or lookup)
                    doc["cacheKey"] = canonical
                    metadata_cache[lookup] = doc
                    metadata_cache[canonical] = doc

            canonical_sequence: list[str] = []
            for raw_key in sequence:
                lookup = str(raw_key).strip()
                if not lookup:
                    continue
                doc = metadata_cache.get(lookup)
                canonical_sequence.append(str(doc["cacheKey"]) if doc else lookup)

            for pol in _POLICIES:
                state = self._states[pol]
                state.manager.set_capacity(target_capacity, preserve_entries=False)
                self._clear_state_telemetry(state)

                for key in canonical_sequence:
                    t0 = perf_counter()
                    now_label = _current_time_label()
                    doc = metadata_cache.get(key)
                    title = str(doc.get("title")) if doc and doc.get("title") else key

                    if key in state.manager:
                        _ = state.manager.get(key)
                        status = "HIT"
                        evicted_key = None
                        state.step_counter += 1
                        meta = state.entries_meta.get(key)
                        if meta is None:
                            state.entries_meta[key] = _EntryMeta(
                                key=key,
                                title=title,
                                frequency=1,
                                inserted_order=state.step_counter,
                                recency_seq=state.step_counter,
                                last_accessed=now_label,
                            )
                        else:
                            meta.frequency += 1
                            meta.recency_seq = state.step_counter
                            meta.last_accessed = now_label
                    else:
                        payload = deepcopy(doc) if doc is not None else {"id": key, "cacheKey": key, "title": title}
                        if doc and doc.get("id"):
                            state.id_to_cache_key[str(doc["id"])] = key
                        state.id_to_cache_key[key] = key

                        evicted_key = _insert_on_miss(state.manager, key, payload)
                        if evicted_key is not None:
                            self._drop_key_aliases(state, evicted_key)
                        status = "MISS"
                        state.step_counter += 1
                        state.entries_meta[key] = _EntryMeta(
                            key=key,
                            title=title,
                            frequency=1,
                            inserted_order=state.step_counter,
                            recency_seq=state.step_counter,
                            last_accessed=now_label,
                        )

                    latency_ms = round(max(0.01, (perf_counter() - t0) * 1000.0), 3)
                    self._record_access_event(
                        state,
                        key=key,
                        title=title,
                        policy=pol,
                        status=status,
                        evicted_key=evicted_key,
                        latency_ms=latency_ms,
                        timestamp=now_label,
                    )

            self._compared_sequence = list(canonical_sequence)
            return self.get_all_stats()

    def invalidate_resource(self, id_or_key: str) -> bool:
        """Remove a resource across all three policy caches if present."""
        if not isinstance(id_or_key, str) or not id_or_key.strip():
            return False
        lookup = id_or_key.strip()
        with self._lock:
            any_removed = False
            for state in self._states.values():
                canonical_key = state.id_to_cache_key.get(lookup, lookup)
                if state.manager.delete(canonical_key):
                    any_removed = True
                self._drop_key_aliases(state, canonical_key)
            return any_removed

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

    def _execute_chunked_policy(
        self,
        *,
        dataset_size: int,
        pool_size: int,
        cache_capacity: int,
        policy: str,
        memory_usage_after_mb: float,
    ) -> MemoryPolicyOutcome:
        """Process a chunked workload through an isolated bounded CacheManager."""
        bounded_manager = CacheManager(algorithm=policy, capacity=cache_capacity)
        chunks_processed = 0
        processed_requests = 0
        t_start = perf_counter()

        for chunk in _iter_memory_workload_chunks(
            dataset_size=dataset_size,
            pool_size=pool_size,
            chunk_size=_MEM_CHUNK_SIZE,
        ):
            chunks_processed += 1
            for key in chunk:
                cached = bounded_manager.get(key, _MISSING)
                if cached is _MISSING:
                    bounded_manager.put(key, key)
                processed_requests += 1

        elapsed_ms = round(max(0.01, (perf_counter() - t_start) * 1000.0), 2)
        stats = bounded_manager.get_stats()
        return MemoryPolicyOutcome(
            policy=policy,  # type: ignore[arg-type]
            cacheCapacity=cache_capacity,
            hits=stats["hits"],
            misses=stats["misses"],
            evictions=stats["evictions"],
            hitRate=round(float(stats["hit_rate"]) * 100.0, 2),
            processedRequests=processed_requests,
            chunksProcessed=chunks_processed,
            memoryUsageAfterMb=memory_usage_after_mb,
            executionTimeMs=elapsed_ms,
            retainedKeys=[str(k) for k in bounded_manager.keys()],
        )

    def get_memory_pressure_state(self) -> MemoryPressureState:
        """Return the current Memory Pressure & Cache Optimization demo snapshot."""
        with self._lock:
            return self._memory_demo.model_copy(deep=True)

    def inject_large_dataset(
        self,
        *,
        dataset_size: int = 10000,
        memory_limit_mb: float = 64.0,
        cache_capacity: int = 16,
        policy: str = "LRU",
    ) -> MemoryPressureState:
        """Simulate memory consumption when processing an unoptimized large dataset."""
        normalized_policy = policy.strip().upper() if isinstance(policy, str) else "LRU"
        if normalized_policy not in _POLICIES:
            CacheManager(algorithm=policy, capacity=cache_capacity)

        with self._lock:
            pool_size = max(cache_capacity * 2, 16)
            before_mb = round(
                _MEM_BASE_RUNTIME_MB + dataset_size * _MEM_RECORD_FOOTPRINT_MB,
                2,
            )
            exceeded = before_mb > memory_limit_mb
            self._memory_demo = MemoryPressureState(
                status="PRESSURE_DETECTED" if exceeded else "WITHIN_LIMIT",
                memoryStatus="EXCEEDED" if exceeded else "WITHIN_LIMIT",
                cacheStatus="DISABLED",
                datasetSize=dataset_size,
                keyPoolSize=pool_size,
                memoryLimitMb=round(float(memory_limit_mb), 2),
                chunkSize=_MEM_CHUNK_SIZE,
                chunksProcessed=0,
                cacheCapacity=cache_capacity,
                selectedPolicy=normalized_policy,  # type: ignore[arg-type]
                memoryUsageBeforeMb=before_mb,
                memoryUsageAfterMb=None,
                memorySavedMb=0.0,
                memoryReductionPct=0.0,
                memoryExceeded=exceeded,
                errorMessage=_MEMORY_LIMIT_ERROR if exceeded else "",
                activeResult=None,
                policyComparisons={},
                source="live",
            )
            return self._memory_demo.model_copy(deep=True)

    def optimize_memory_workload(
        self,
        *,
        action: str = "optimize_policy",
        policy: Optional[str] = None,
        cache_capacity: Optional[int] = None,
    ) -> MemoryPressureState:
        """Process the injected workload in chunks using a bounded cache policy."""
        with self._lock:
            demo = self._memory_demo
            if demo.datasetSize <= 0:
                raise ValueError("Inject a large dataset before running cache optimization.")

            target_policy = (
                policy.strip().upper()
                if isinstance(policy, str) and policy.strip()
                else demo.selectedPolicy
            )
            if target_policy not in _POLICIES:
                CacheManager(algorithm=target_policy, capacity=demo.cacheCapacity)

            target_capacity = (
                cache_capacity if cache_capacity is not None else demo.cacheCapacity
            )
            pool_size = max(target_capacity * 2, 16)
            active_chunk_len = min(demo.datasetSize, _MEM_CHUNK_SIZE)
            optimized_mb = round(
                _MEM_BASE_RUNTIME_MB
                + active_chunk_len * _MEM_CHUNK_BUFFER_ENTRY_MB
                + target_capacity * _MEM_CACHE_SLOT_MB,
                2,
            )

            existing_comparisons = (
                dict(demo.policyComparisons)
                if target_capacity == demo.cacheCapacity and pool_size == demo.keyPoolSize
                else {}
            )

            if optimized_mb > demo.memoryLimitMb:
                self._memory_demo = demo.model_copy(
                    update={
                        "status": "OPTIMIZATION_FAILED",
                        "memoryStatus": "EXCEEDED",
                        "cacheStatus": "ENABLED" if action == "enable_cache" else "OPTIMIZED",
                        "keyPoolSize": pool_size,
                        "cacheCapacity": target_capacity,
                        "selectedPolicy": target_policy,
                        "chunksProcessed": 0,
                        "memoryUsageAfterMb": optimized_mb,
                        "memorySavedMb": 0.0,
                        "memoryReductionPct": 0.0,
                        "memoryExceeded": True,
                        "errorMessage": (
                            f"{_MEMORY_LIMIT_ERROR} Bounded cache footprint ({optimized_mb:.2f} MB) "
                            f"still exceeds configured limit ({demo.memoryLimitMb:.2f} MB)."
                        ),
                        "activeResult": None,
                        "policyComparisons": {},
                    },
                    deep=True,
                )
                return self._memory_demo.model_copy(deep=True)

            policies_to_run = (
                _POLICIES if action == "compare_all" else (target_policy,)
            )
            for pol in policies_to_run:
                existing_comparisons[pol] = self._execute_chunked_policy(
                    dataset_size=demo.datasetSize,
                    pool_size=pool_size,
                    cache_capacity=target_capacity,
                    policy=pol,
                    memory_usage_after_mb=optimized_mb,
                )

            active_outcome = existing_comparisons[target_policy]
            before_mb = demo.memoryUsageBeforeMb
            saved_mb = round(max(0.0, before_mb - optimized_mb), 2)
            reduction_pct = (
                round(max(0.0, ((before_mb - optimized_mb) / before_mb) * 100.0), 1)
                if before_mb > 0
                else 0.0
            )
            expected_chunks = ceil(demo.datasetSize / _MEM_CHUNK_SIZE)

            self._memory_demo = MemoryPressureState(
                status="CACHE_ENABLED" if action == "enable_cache" else "OPTIMIZED",
                memoryStatus="OPTIMIZED",
                cacheStatus="ENABLED" if action == "enable_cache" else "OPTIMIZED",
                datasetSize=demo.datasetSize,
                keyPoolSize=pool_size,
                memoryLimitMb=demo.memoryLimitMb,
                chunkSize=_MEM_CHUNK_SIZE,
                chunksProcessed=expected_chunks,
                cacheCapacity=target_capacity,
                selectedPolicy=target_policy,  # type: ignore[arg-type]
                memoryUsageBeforeMb=before_mb,
                memoryUsageAfterMb=optimized_mb,
                memorySavedMb=saved_mb,
                memoryReductionPct=reduction_pct,
                memoryExceeded=False,
                errorMessage="",
                activeResult=active_outcome,
                policyComparisons=existing_comparisons,
                source="live",
            )
            return self._memory_demo.model_copy(deep=True)

    def reset_memory_demo(self) -> MemoryPressureState:
        """Reset the Memory Pressure & Cache Optimization demo back to idle."""
        with self._lock:
            self._memory_demo = MemoryPressureState(source="live")
            return self._memory_demo.model_copy(deep=True)

"""Unified cache manager coordinating FIFO, LRU, and LFU cache policies."""

from collections.abc import Callable
from enum import Enum
from threading import RLock
from typing import Any, Protocol, runtime_checkable

from app.cache.fifo import FIFOCache
from app.cache.lfu import LFUCache
from app.cache.lru import LRUCache

_MISSING = object()


class CacheAlgorithm(str, Enum):
    """Supported in-memory cache replacement algorithms."""

    FIFO = "FIFO"
    LRU = "LRU"
    LFU = "LFU"

    def __str__(self) -> str:
        """Return the canonical uppercase algorithm name."""
        return self.value


@runtime_checkable
class CachePolicy(Protocol):
    """Structural interface shared by all cache replacement implementations."""

    @property
    def capacity(self) -> int:
        """Return the maximum number of items the cache can hold."""

    def get(self, key: Any, default: Any = None) -> Any:
        """Return the cached value for ``key`` or ``default`` if absent."""

    def put(self, key: Any, value: Any) -> None:
        """Insert or update ``key`` with ``value``."""

    def delete(self, key: Any) -> bool:
        """Remove ``key`` if present and return whether it existed."""

    def clear(self) -> None:
        """Remove all entries and reset cache statistics."""

    def keys(self) -> list[Any]:
        """Return currently cached keys."""

    def get_stats(self) -> dict[str, Any]:
        """Return a snapshot of cache usage and hit/miss statistics."""

    def __len__(self) -> int:
        """Return the number of items currently stored."""

    def __contains__(self, key: Any) -> bool:
        """Return whether ``key`` is currently cached."""


CACHE_POLICIES: dict[CacheAlgorithm, type[CachePolicy]] = {
    CacheAlgorithm.FIFO: FIFOCache,
    CacheAlgorithm.LRU: LRUCache,
    CacheAlgorithm.LFU: LFUCache,
}


def _normalize_algorithm(algorithm: str | CacheAlgorithm) -> CacheAlgorithm:
    """Validate and normalize an algorithm name or enum value."""
    if isinstance(algorithm, CacheAlgorithm):
        return algorithm
    if not isinstance(algorithm, str):
        raise TypeError("Algorithm must be a string or CacheAlgorithm.")

    normalized = algorithm.strip().upper()
    try:
        return CacheAlgorithm(normalized)
    except ValueError as exc:
        supported = ", ".join(alg.value for alg in CacheAlgorithm)
        raise ValueError(
            f"Unsupported cache algorithm {algorithm!r}. Supported: {supported}."
        ) from exc


class CacheManager:
    """Thread-safe manager providing a single interface over FIFO, LRU, and LFU.

    Supports runtime algorithm switching, capacity reconfiguration, optional
    entry migration, and cache-aside loading via ``get_or_load``.
    """

    def __init__(
        self,
        algorithm: str | CacheAlgorithm = CacheAlgorithm.LRU,
        capacity: int = 100,
    ) -> None:
        """Initialize the manager with the selected cache algorithm and capacity."""
        self._lock = RLock()
        normalized_algorithm = _normalize_algorithm(algorithm)
        self._algorithm: CacheAlgorithm = normalized_algorithm
        self._cache: CachePolicy = self._create_cache(normalized_algorithm, capacity)

    @staticmethod
    def _create_cache(algorithm: CacheAlgorithm, capacity: int) -> CachePolicy:
        """Instantiate a cache backend for the given algorithm and capacity."""
        policy_cls = CACHE_POLICIES[algorithm]
        return policy_cls(capacity)

    @staticmethod
    def available_algorithms() -> tuple[str, ...]:
        """Return the tuple of supported cache algorithm identifiers."""
        return tuple(alg.value for alg in CacheAlgorithm)

    @property
    def algorithm(self) -> str:
        """Return the active cache algorithm name."""
        with self._lock:
            return self._algorithm.value

    @property
    def capacity(self) -> int:
        """Return the active cache capacity."""
        with self._lock:
            return self._cache.capacity

    def get(self, key: Any, default: Any = None) -> Any:
        """Return the cached value for ``key`` or ``default`` if absent."""
        with self._lock:
            return self._cache.get(key, default)

    def put(self, key: Any, value: Any) -> None:
        """Insert or update ``key`` with ``value`` in the active cache."""
        with self._lock:
            self._cache.put(key, value)

    def get_or_load(self, key: Any, loader: Callable[[], Any]) -> Any:
        """Return the cached value for ``key``, or compute, store, and return it.

        Uses an internal sentinel so cached ``None`` values still count as hits
        without invoking ``loader`` again.
        """
        if not callable(loader):
            raise TypeError("Loader must be callable.")

        with self._lock:
            cached = self._cache.get(key, _MISSING)
            if cached is not _MISSING:
                return cached

            value = loader()
            self._cache.put(key, value)
            return value

    def delete(self, key: Any) -> bool:
        """Remove ``key`` from the active cache if present."""
        with self._lock:
            return self._cache.delete(key)

    def clear(self) -> None:
        """Clear all entries and reset statistics on the active cache."""
        with self._lock:
            self._cache.clear()

    def keys(self) -> list[Any]:
        """Return the keys currently stored in the active cache."""
        with self._lock:
            return self._cache.keys()

    def get_stats(self) -> dict[str, Any]:
        """Return a snapshot of the active cache's statistics."""
        with self._lock:
            return dict(self._cache.get_stats())

    def _rebuild_cache(
        self,
        algorithm: CacheAlgorithm,
        capacity: int,
        *,
        preserve_entries: bool,
    ) -> None:
        """Replace the underlying cache instance, optionally migrating entries."""
        # Construct the new cache first so invalid inputs never alter live state.
        new_cache = self._create_cache(algorithm, capacity)
        if preserve_entries:
            snapshot = [(key, self._cache.get(key)) for key in self._cache.keys()]
            for key, value in snapshot:
                new_cache.put(key, value)

        self._algorithm = algorithm
        self._cache = new_cache

    def switch_algorithm(
        self,
        algorithm: str | CacheAlgorithm,
        *,
        capacity: int | None = None,
        preserve_entries: bool = False,
    ) -> None:
        """Switch to another cache replacement algorithm at runtime.

        When ``preserve_entries`` is ``True``, current entries are migrated to
        the new cache in ``keys()`` order; otherwise the new cache starts empty.
        """
        with self._lock:
            target_algorithm = _normalize_algorithm(algorithm)
            target_capacity = self._cache.capacity if capacity is None else capacity
            self._rebuild_cache(
                target_algorithm,
                target_capacity,
                preserve_entries=preserve_entries,
            )

    def set_capacity(
        self,
        capacity: int,
        *,
        preserve_entries: bool = False,
    ) -> None:
        """Reconfigure the cache capacity while keeping the active algorithm."""
        with self._lock:
            self._rebuild_cache(
                self._algorithm,
                capacity,
                preserve_entries=preserve_entries,
            )

    def __len__(self) -> int:
        """Return the number of items currently held in the active cache."""
        with self._lock:
            return len(self._cache)

    def __contains__(self, key: Any) -> bool:
        """Return whether ``key`` is present in the active cache."""
        with self._lock:
            return key in self._cache

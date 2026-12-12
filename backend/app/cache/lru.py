"""Least Recently Used (LRU) cache implementation."""

from collections import OrderedDict
from typing import Any


class LRUCache:
    """In-memory cache that evicts the least recently used item when full.

    Items are tracked in usage order using an ``OrderedDict``:
    - The beginning holds the least recently used (oldest accessed) item.
    - The end holds the most recently used (latest accessed or inserted) item.
    - Accessing or updating an existing key moves it to the end.
    - When at full capacity, inserting a new key evicts the item at the beginning.
    """

    def __init__(self, capacity: int) -> None:
        """Initialize the LRU cache with a positive integer capacity."""
        if isinstance(capacity, bool) or not isinstance(capacity, int):
            raise TypeError("Capacity must be an integer.")
        if capacity <= 0:
            raise ValueError("Capacity must be greater than zero.")

        self._capacity: int = capacity
        self._items: OrderedDict[Any, Any] = OrderedDict()
        self._hits: int = 0
        self._misses: int = 0
        self._evictions: int = 0

    @property
    def capacity(self) -> int:
        """Return the maximum number of items the cache can hold."""
        return self._capacity

    def get(self, key: Any, default: Any = None) -> Any:
        """Return the cached value for ``key`` or ``default`` if absent.

        Accessing an existing key marks it as most recently used and records
        a cache hit; missing keys record a miss.
        """
        if key in self._items:
            self._hits += 1
            self._items.move_to_end(key)
            return self._items[key]

        self._misses += 1
        return default

    def put(self, key: Any, value: Any) -> None:
        """Insert or update ``key`` with ``value``.

        Updating an existing key replaces its value and moves it to the most
        recently used position without creating duplicates or triggering
        eviction. Inserting a new key into a full cache evicts the least
        recently used entry first.
        """
        if key in self._items:
            self._items[key] = value
            self._items.move_to_end(key)
            return

        if len(self._items) >= self._capacity:
            self._items.popitem(last=False)
            self._evictions += 1

        self._items[key] = value

    def delete(self, key: Any) -> bool:
        """Remove ``key`` from the cache if present.

        Returns ``True`` if the key existed and was removed, or ``False``
        otherwise.
        """
        if key not in self._items:
            return False

        del self._items[key]
        return True

    def clear(self) -> None:
        """Remove all cached entries and reset cache statistics."""
        self._items.clear()
        self._hits = 0
        self._misses = 0
        self._evictions = 0

    def keys(self) -> list[Any]:
        """Return cached keys from least recently used to most recently used."""
        return list(self._items.keys())

    def get_stats(self) -> dict[str, Any]:
        """Return a snapshot of cache usage and hit/miss statistics."""
        total_requests = self._hits + self._misses
        hit_rate = round(self._hits / total_requests, 4) if total_requests > 0 else 0.0
        return {
            "algorithm": "LRU",
            "capacity": self._capacity,
            "size": len(self._items),
            "hits": self._hits,
            "misses": self._misses,
            "evictions": self._evictions,
            "hit_rate": hit_rate,
        }

    def __len__(self) -> int:
        """Return the current number of items stored in the cache."""
        return len(self._items)

    def __contains__(self, key: Any) -> bool:
        """Return whether ``key`` is present without changing usage order or stats."""
        return key in self._items

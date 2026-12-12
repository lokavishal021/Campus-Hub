"""Least Frequently Used (LFU) cache implementation."""

from collections import OrderedDict, defaultdict
from typing import Any


class LFUCache:
    """In-memory cache that evicts the least frequently used item when full.

    Items are grouped by access frequency, and each frequency group keeps keys
    in least-recently-used to most-recently-used order using ``OrderedDict``:
    - A new key is inserted with frequency ``1``.
    - Accessing a key with ``get`` or updating it with ``put`` increments its
      frequency by ``1`` and marks it as most recently used in the new group.
    - When at full capacity, inserting a new key evicts the least recently used
      item from the lowest active frequency group (``_min_freq``).
    """

    def __init__(self, capacity: int) -> None:
        """Initialize the LFU cache with a positive integer capacity."""
        if isinstance(capacity, bool) or not isinstance(capacity, int):
            raise TypeError("Capacity must be an integer.")
        if capacity <= 0:
            raise ValueError("Capacity must be greater than zero.")

        self._capacity: int = capacity
        self._values: dict[Any, Any] = {}
        self._freqs: dict[Any, int] = {}
        self._freq_groups: defaultdict[int, OrderedDict[Any, None]] = defaultdict(
            OrderedDict
        )
        self._min_freq: int = 0
        self._hits: int = 0
        self._misses: int = 0
        self._evictions: int = 0

    @property
    def capacity(self) -> int:
        """Return the maximum number of items the cache can hold."""
        return self._capacity

    def _touch(self, key: Any) -> None:
        """Increment ``key``'s frequency by 1 and update its recent usage order."""
        current_freq = self._freqs[key]
        group = self._freq_groups[current_freq]
        del group[key]

        if not group:
            del self._freq_groups[current_freq]
            if current_freq == self._min_freq:
                self._min_freq += 1

        new_freq = current_freq + 1
        self._freqs[key] = new_freq
        self._freq_groups[new_freq][key] = None

    def get(self, key: Any, default: Any = None) -> Any:
        """Return the cached value for ``key`` or ``default`` if absent.

        A successful lookup increments the key's frequency by 1, updates its
        recent usage order, and records a cache hit. A miss does not alter any
        frequencies.
        """
        if key not in self._values:
            self._misses += 1
            return default

        self._hits += 1
        self._touch(key)
        return self._values[key]

    def put(self, key: Any, value: Any) -> None:
        """Insert or update ``key`` with ``value``.

        Updating an existing key replaces its value, increments its frequency by
        1, and updates its recent usage order without creating duplicates.
        Inserting a new key into a full cache evicts the least frequently used
        entry (breaking ties by least recently used) and inserts the new key at
        frequency 1.
        """
        if key in self._values:
            self._values[key] = value
            self._touch(key)
            return

        if len(self._values) >= self._capacity:
            lowest_group = self._freq_groups[self._min_freq]
            evicted_key, _ = lowest_group.popitem(last=False)
            if not lowest_group:
                del self._freq_groups[self._min_freq]
            del self._values[evicted_key]
            del self._freqs[evicted_key]
            self._evictions += 1

        self._values[key] = value
        self._freqs[key] = 1
        self._freq_groups[1][key] = None
        self._min_freq = 1

    def delete(self, key: Any) -> bool:
        """Remove ``key`` and its frequency metadata if present.

        Returns ``True`` if the key existed and was removed, or ``False``
        otherwise.
        """
        if key not in self._values:
            return False

        freq = self._freqs.pop(key)
        del self._values[key]
        group = self._freq_groups[freq]
        del group[key]

        if not group:
            del self._freq_groups[freq]

        if not self._values:
            self._min_freq = 0
        elif freq == self._min_freq and freq not in self._freq_groups:
            self._min_freq = min(self._freq_groups)

        return True

    def clear(self) -> None:
        """Remove all cached entries, frequency metadata, and reset statistics."""
        self._values.clear()
        self._freqs.clear()
        self._freq_groups.clear()
        self._min_freq = 0
        self._hits = 0
        self._misses = 0
        self._evictions = 0

    def keys(self) -> list[Any]:
        """Return currently cached keys without changing frequencies or stats."""
        return list(self._values.keys())

    def get_stats(self) -> dict[str, Any]:
        """Return a snapshot of cache usage and hit/miss statistics."""
        total_requests = self._hits + self._misses
        hit_rate = round(self._hits / total_requests, 4) if total_requests > 0 else 0.0
        return {
            "algorithm": "LFU",
            "capacity": self._capacity,
            "size": len(self._values),
            "hits": self._hits,
            "misses": self._misses,
            "evictions": self._evictions,
            "hit_rate": hit_rate,
        }

    def __len__(self) -> int:
        """Return the current number of items stored in the cache."""
        return len(self._values)

    def __contains__(self, key: Any) -> bool:
        """Return whether ``key`` is present without changing frequencies or stats."""
        return key in self._values

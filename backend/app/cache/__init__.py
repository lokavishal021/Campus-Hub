"""Cache replacement algorithms and unified cache manager."""

from app.cache.fifo import FIFOCache
from app.cache.lfu import LFUCache
from app.cache.lru import LRUCache
from app.cache.manager import (
    CACHE_POLICIES,
    CacheAlgorithm,
    CacheManager,
    CachePolicy,
)

__all__ = [
    "CACHE_POLICIES",
    "CacheAlgorithm",
    "CacheManager",
    "CachePolicy",
    "FIFOCache",
    "LFUCache",
    "LRUCache",
]

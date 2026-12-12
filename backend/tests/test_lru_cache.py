"""Unit tests for the LRU cache implementation."""

import unittest

from app.cache.lru import LRUCache


class TestLRUCache(unittest.TestCase):
    """Test suite covering LRUCache operations and edge cases."""

    def test_insert_and_get_hit_and_miss(self) -> None:
        cache = LRUCache(capacity=3)
        cache.put("a", 1)
        cache.put("b", 2)

        self.assertEqual(cache.get("a"), 1)
        self.assertEqual(cache.get("b"), 2)
        self.assertIsNone(cache.get("missing"))
        self.assertEqual(cache.get("missing", "fallback"), "fallback")

        stats = cache.get_stats()
        self.assertEqual(stats["algorithm"], "LRU")
        self.assertEqual(stats["capacity"], 3)
        self.assertEqual(stats["size"], 2)
        self.assertEqual(stats["hits"], 2)
        self.assertEqual(stats["misses"], 2)
        self.assertEqual(stats["evictions"], 0)
        self.assertEqual(stats["hit_rate"], 0.5)

    def test_none_value_counts_as_hit(self) -> None:
        cache = LRUCache(capacity=2)
        cache.put("nullable", None)

        self.assertIn("nullable", cache)
        self.assertIsNone(cache.get("nullable", "default-not-used"))

        stats = cache.get_stats()
        self.assertEqual(stats["hits"], 1)
        self.assertEqual(stats["misses"], 0)

    def test_get_updates_lru_order(self) -> None:
        cache = LRUCache(capacity=3)
        cache.put("a", 1)
        cache.put("b", 2)
        cache.put("c", 3)

        # Accessing "a" moves it to the most recently used position.
        self.assertEqual(cache.get("a"), 1)
        self.assertEqual(cache.keys(), ["b", "c", "a"])

        # Adding "d" must evict "b" (now the least recently used), not "a".
        cache.put("d", 4)
        self.assertIsNone(cache.get("b"))
        self.assertEqual(cache.keys(), ["c", "a", "d"])

    def test_update_existing_key_moves_to_most_recent_and_avoids_duplicates(self) -> None:
        cache = LRUCache(capacity=2)
        cache.put("a", 1)
        cache.put("b", 2)

        # Repeatedly updating "a" must not create duplicates or evict,
        # and must promote "a" to the most recently used position.
        cache.put("a", 10)
        cache.put("a", 20)

        self.assertEqual(len(cache), 2)
        self.assertEqual(cache.keys(), ["b", "a"])
        self.assertEqual(cache.get("a"), 20)
        self.assertEqual(cache.get_stats()["evictions"], 0)

        # Now "b" is the least recently used, so inserting "c" evicts "b".
        cache.put("c", 3)
        self.assertIsNone(cache.get("b"))
        self.assertEqual(cache.keys(), ["a", "c"])
        self.assertEqual(cache.get_stats()["evictions"], 1)

    def test_evicts_least_recently_used_item_when_full(self) -> None:
        cache = LRUCache(capacity=3)
        cache.put("first", 1)
        cache.put("second", 2)
        cache.put("third", 3)

        # Touch "first" and "second", leaving "third" as least recently used.
        cache.get("first")
        cache.get("second")

        cache.put("fourth", 4)
        self.assertIsNone(cache.get("third"))
        self.assertEqual(cache.keys(), ["first", "second", "fourth"])
        self.assertEqual(cache.get_stats()["evictions"], 1)

    def test_capacity_one(self) -> None:
        cache = LRUCache(capacity=1)
        cache.put("only", "v1")
        self.assertEqual(cache.get("only"), "v1")

        # Updating the single key works without eviction.
        cache.put("only", "v2")
        self.assertEqual(len(cache), 1)
        self.assertEqual(cache.get("only"), "v2")
        self.assertEqual(cache.get_stats()["evictions"], 0)

        # Inserting a new key evicts the existing one.
        cache.put("next", "v3")
        self.assertIsNone(cache.get("only"))
        self.assertEqual(cache.get("next"), "v3")
        self.assertEqual(cache.get_stats()["evictions"], 1)

    def test_invalid_capacities_raise_errors(self) -> None:
        for bad_value in (0, -1, -100):
            with self.subTest(capacity=bad_value):
                with self.assertRaises(ValueError):
                    LRUCache(bad_value)

        for wrong_type in (True, False, 1.5, "3", None):
            with self.subTest(capacity=wrong_type):
                with self.assertRaises(TypeError):
                    LRUCache(wrong_type)  # type: ignore[arg-type]

    def test_delete_existing_and_missing_keys(self) -> None:
        cache = LRUCache(capacity=2)
        cache.put("a", 1)
        cache.put("b", 2)

        self.assertTrue(cache.delete("a"))
        self.assertFalse(cache.delete("a"))
        self.assertFalse(cache.delete("never-existed"))

        self.assertEqual(len(cache), 1)
        self.assertIsNone(cache.get("a"))

        # Freeing a slot via delete allows inserting "c" without evicting "b".
        cache.put("c", 3)
        self.assertEqual(cache.get("b"), 2)
        self.assertEqual(cache.get("c"), 3)
        self.assertEqual(cache.get_stats()["evictions"], 0)

    def test_clear_empties_cache_and_resets_stats(self) -> None:
        cache = LRUCache(capacity=2)
        cache.put("a", 1)
        cache.put("b", 2)
        cache.put("c", 3)  # Triggers 1 eviction.
        cache.get("b")     # 1 hit.
        cache.get("a")     # 1 miss.

        cache.clear()

        self.assertEqual(len(cache), 0)
        self.assertEqual(cache.keys(), [])
        stats = cache.get_stats()
        self.assertEqual(stats["size"], 0)
        self.assertEqual(stats["hits"], 0)
        self.assertEqual(stats["misses"], 0)
        self.assertEqual(stats["evictions"], 0)
        self.assertEqual(stats["hit_rate"], 0.0)

        # Cache remains usable after clearing.
        cache.put("fresh", 42)
        self.assertEqual(cache.get("fresh"), 42)


if __name__ == "__main__":
    unittest.main()

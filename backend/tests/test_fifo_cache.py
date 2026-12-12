"""Unit tests for the FIFO cache implementation."""

import unittest

from app.cache.fifo import FIFOCache


class TestFIFOCache(unittest.TestCase):
    """Test suite covering FIFOCache operations and edge cases."""

    def test_insert_and_get_hit_and_miss(self) -> None:
        cache = FIFOCache(capacity=3)
        cache.put("a", 1)
        cache.put("b", 2)

        self.assertEqual(cache.get("a"), 1)
        self.assertEqual(cache.get("b"), 2)
        self.assertIsNone(cache.get("missing"))
        self.assertEqual(cache.get("missing", "fallback"), "fallback")

        stats = cache.get_stats()
        self.assertEqual(stats["algorithm"], "FIFO")
        self.assertEqual(stats["capacity"], 3)
        self.assertEqual(stats["size"], 2)
        self.assertEqual(stats["hits"], 2)
        self.assertEqual(stats["misses"], 2)
        self.assertEqual(stats["evictions"], 0)
        self.assertEqual(stats["hit_rate"], 0.5)

    def test_none_value_counts_as_hit(self) -> None:
        cache = FIFOCache(capacity=2)
        cache.put("nullable", None)

        self.assertIn("nullable", cache)
        self.assertIsNone(cache.get("nullable", "default-not-used"))

        stats = cache.get_stats()
        self.assertEqual(stats["hits"], 1)
        self.assertEqual(stats["misses"], 0)

    def test_evicts_oldest_inserted_item_when_full(self) -> None:
        cache = FIFOCache(capacity=3)
        cache.put("first", 1)
        cache.put("second", 2)
        cache.put("third", 3)

        # Adding a fourth key must evict "first".
        cache.put("fourth", 4)

        self.assertIsNone(cache.get("first"))
        self.assertEqual(cache.get("second"), 2)
        self.assertEqual(cache.get("third"), 3)
        self.assertEqual(cache.get("fourth"), 4)
        self.assertEqual(cache.keys(), ["second", "third", "fourth"])

        # Adding a fifth key must evict "second".
        cache.put("fifth", 5)
        self.assertIsNone(cache.get("second"))
        self.assertEqual(cache.keys(), ["third", "fourth", "fifth"])
        self.assertEqual(cache.get_stats()["evictions"], 2)

    def test_get_does_not_change_insertion_order(self) -> None:
        cache = FIFOCache(capacity=2)
        cache.put("oldest", 10)
        cache.put("newest", 20)

        # Repeatedly accessing "oldest" must NOT refresh its position.
        self.assertEqual(cache.get("oldest"), 10)
        self.assertEqual(cache.get("oldest"), 10)

        cache.put("third", 30)

        self.assertIsNone(cache.get("oldest"))
        self.assertEqual(cache.get("newest"), 20)
        self.assertEqual(cache.get("third"), 30)
        self.assertEqual(cache.keys(), ["newest", "third"])

    def test_update_existing_key_does_not_duplicate_or_evict(self) -> None:
        cache = FIFOCache(capacity=2)
        cache.put("a", 1)
        cache.put("b", 2)

        # Updating "a" must replace its value without duplicating or evicting.
        cache.put("a", 100)

        self.assertEqual(len(cache), 2)
        self.assertEqual(cache.keys(), ["a", "b"])
        self.assertEqual(cache.get("a"), 100)
        self.assertEqual(cache.get("b"), 2)
        self.assertEqual(cache.get_stats()["evictions"], 0)

        # "a" was still inserted first, so inserting "c" evicts "a".
        cache.put("c", 3)
        self.assertIsNone(cache.get("a"))
        self.assertEqual(cache.keys(), ["b", "c"])

    def test_capacity_one(self) -> None:
        cache = FIFOCache(capacity=1)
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
                    FIFOCache(bad_value)

        for wrong_type in (True, False, 1.5, "3", None):
            with self.subTest(capacity=wrong_type):
                with self.assertRaises(TypeError):
                    FIFOCache(wrong_type)  # type: ignore[arg-type]

    def test_delete_existing_and_missing_keys(self) -> None:
        cache = FIFOCache(capacity=2)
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
        cache = FIFOCache(capacity=2)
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

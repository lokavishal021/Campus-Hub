"""Unit tests for the LFU cache implementation."""

import unittest

from app.cache.lfu import LFUCache


class TestLFUCache(unittest.TestCase):
    """Test suite covering LFUCache operations and edge cases."""

    def test_insert_and_get_hit_and_miss_stats(self) -> None:
        cache = LFUCache(capacity=3)
        cache.put("a", 1)
        cache.put("b", 2)

        self.assertEqual(cache.get("a"), 1)
        self.assertEqual(cache.get("b"), 2)
        self.assertIsNone(cache.get("missing"))
        self.assertEqual(cache.get("missing", "fallback"), "fallback")

        stats = cache.get_stats()
        self.assertEqual(stats["algorithm"], "LFU")
        self.assertEqual(stats["capacity"], 3)
        self.assertEqual(stats["size"], 2)
        self.assertEqual(stats["hits"], 2)
        self.assertEqual(stats["misses"], 2)
        self.assertEqual(stats["evictions"], 0)
        self.assertEqual(stats["hit_rate"], 0.5)

    def test_none_value_counts_as_hit(self) -> None:
        cache = LFUCache(capacity=2)
        cache.put("nullable", None)

        self.assertIn("nullable", cache)
        self.assertIsNone(cache.get("nullable", "default-not-used"))

        stats = cache.get_stats()
        self.assertEqual(stats["hits"], 1)
        self.assertEqual(stats["misses"], 0)

    def test_get_increments_frequency_and_evicts_lowest_frequency(self) -> None:
        cache = LFUCache(capacity=3)
        cache.put("a", 1)  # freq 1
        cache.put("b", 2)  # freq 1
        cache.put("c", 3)  # freq 1

        # Access "a" twice (freq 3) and "c" once (freq 2); "b" stays at freq 1.
        self.assertEqual(cache.get("a"), 1)
        self.assertEqual(cache.get("a"), 1)
        self.assertEqual(cache.get("c"), 3)

        # Cache miss must not change any frequencies.
        self.assertIsNone(cache.get("nonexistent"))

        # Inserting "d" must evict "b" (lowest frequency = 1).
        cache.put("d", 4)
        self.assertNotIn("b", cache)
        self.assertIn("a", cache)
        self.assertIn("c", cache)
        self.assertIn("d", cache)
        self.assertEqual(cache.get_stats()["evictions"], 1)

    def test_new_item_starts_at_frequency_one(self) -> None:
        cache = LFUCache(capacity=2)
        cache.put("a", 1)  # freq 1
        cache.get("a")     # freq 2
        cache.put("b", 2)  # freq 1 (new item)
        cache.get("b")     # freq 2

        # Both "a" and "b" are freq 2; "c" enters at freq 1 and evicts "a" (LRU tie).
        cache.put("c", 3)  # "c" has freq 1, "b" has freq 2
        self.assertNotIn("a", cache)

        # Now inserting "d" must evict "c" (freq 1), NOT "b" (freq 2).
        cache.put("d", 4)
        self.assertNotIn("c", cache)
        self.assertIn("b", cache)
        self.assertIn("d", cache)

    def test_put_update_increments_frequency_without_duplicates(self) -> None:
        cache = LFUCache(capacity=2)
        cache.put("a", 1)   # freq 1
        cache.put("b", 2)   # freq 1

        # Repeated updates on "a" increment its frequency and never duplicate it.
        cache.put("a", 10)  # freq 2
        cache.put("a", 20)  # freq 3

        self.assertEqual(len(cache), 2)
        self.assertEqual(sorted(cache.keys()), ["a", "b"])
        self.assertEqual(cache.get("a"), 20)
        self.assertEqual(cache.get_stats()["evictions"], 0)

        # "b" still has freq 1, so inserting "c" must evict "b".
        cache.put("c", 3)
        self.assertNotIn("b", cache)
        self.assertIn("a", cache)
        self.assertIn("c", cache)

    def test_lru_tie_breaker_when_frequencies_equal(self) -> None:
        cache = LFUCache(capacity=3)
        cache.put("a", 1)  # freq 1
        cache.put("b", 2)  # freq 1
        cache.put("c", 3)  # freq 1

        # Access all keys so each has freq 2; order of recency becomes b, c, a.
        cache.get("b")
        cache.get("c")
        cache.get("a")

        # Tie at min_freq=2: "b" was used least recently, so "b" is evicted.
        cache.put("d", 4)
        self.assertNotIn("b", cache)
        self.assertIn("c", cache)
        self.assertIn("a", cache)
        self.assertIn("d", cache)

    def test_min_frequency_tracking_after_eviction_and_multiple_evictions(self) -> None:
        cache = LFUCache(capacity=2)
        cache.put("a", 1)  # freq 1
        cache.put("b", 2)  # freq 1
        cache.get("a")     # freq 2
        cache.get("a")     # freq 3
        cache.get("b")     # freq 2 (min_freq is now 2)

        # Evicts "b" (freq 2), inserts "c" (freq 1, min_freq becomes 1).
        cache.put("c", 3)
        self.assertNotIn("b", cache)

        # Promote "c" to freq 2, then evict "c" (freq 2 < "a"'s freq 3).
        cache.get("c")     # freq 2
        cache.put("d", 4)  # Evicts "c" (freq 2), inserts "d" (freq 1)
        self.assertNotIn("c", cache)
        self.assertIn("a", cache)
        self.assertIn("d", cache)

        # Promote "d" to freq 4 so it exceeds "a" (freq 3).
        cache.get("d")     # freq 2
        cache.get("d")     # freq 3
        cache.get("d")     # freq 4

        # Next eviction must remove "a" (freq 3 < "d"'s freq 4).
        cache.put("e", 5)
        self.assertNotIn("a", cache)
        self.assertIn("d", cache)
        self.assertIn("e", cache)
        self.assertEqual(cache.get_stats()["evictions"], 3)

    def test_capacity_one(self) -> None:
        cache = LFUCache(capacity=1)
        cache.put("only", "v1")
        self.assertEqual(cache.get("only"), "v1")

        # Updating the single key works without eviction.
        cache.put("only", "v2")
        self.assertEqual(len(cache), 1)
        self.assertEqual(cache.get("only"), "v2")
        self.assertEqual(cache.get_stats()["evictions"], 0)

        # Inserting a new key evicts "only" regardless of its high frequency.
        cache.put("next", "v3")
        self.assertNotIn("only", cache)
        self.assertEqual(cache.get("next"), "v3")
        self.assertEqual(cache.get_stats()["evictions"], 1)

    def test_invalid_capacities_raise_errors(self) -> None:
        for bad_value in (0, -1, -100):
            with self.subTest(capacity=bad_value):
                with self.assertRaises(ValueError):
                    LFUCache(bad_value)

        for wrong_type in (True, False, 1.5, "3", None):
            with self.subTest(capacity=wrong_type):
                with self.assertRaises(TypeError):
                    LFUCache(wrong_type)  # type: ignore[arg-type]

    def test_delete_existing_and_missing_keys_updates_min_freq(self) -> None:
        cache = LFUCache(capacity=2)
        cache.put("a", 1)  # freq 1
        cache.put("b", 2)  # freq 1
        cache.get("b")     # freq 2

        self.assertTrue(cache.delete("a"))
        self.assertFalse(cache.delete("a"))
        self.assertFalse(cache.delete("never-existed"))
        self.assertEqual(len(cache), 1)

        # Freeing a slot lets "c" enter without evicting "b".
        cache.put("c", 3)  # freq 1
        self.assertIn("b", cache)
        self.assertIn("c", cache)
        self.assertEqual(cache.get_stats()["evictions"], 0)

        # Re-inserting deleted key "a" starts fresh at freq 1 and evicts "c" (freq 1), not "b" (freq 2).
        cache.put("a", 100)
        self.assertNotIn("c", cache)
        self.assertIn("b", cache)
        self.assertIn("a", cache)

    def test_clear_empties_cache_and_resets_stats_and_frequencies(self) -> None:
        cache = LFUCache(capacity=2)
        cache.put("a", 1)
        cache.get("a")
        cache.get("a")
        cache.put("b", 2)
        cache.put("c", 3)  # Triggers 1 eviction ("b").
        cache.get("missing")

        cache.clear()

        self.assertEqual(len(cache), 0)
        self.assertEqual(cache.keys(), [])
        stats = cache.get_stats()
        self.assertEqual(stats["size"], 0)
        self.assertEqual(stats["hits"], 0)
        self.assertEqual(stats["misses"], 0)
        self.assertEqual(stats["evictions"], 0)
        self.assertEqual(stats["hit_rate"], 0.0)

        # "a" starts fresh at frequency 1 after clear.
        cache.put("a", 10)  # freq 1
        cache.put("b", 20)  # freq 1
        cache.get("b")      # freq 2
        cache.put("c", 30)  # Evicts "a" (freq 1), proving old frequency was cleared.
        self.assertNotIn("a", cache)
        self.assertIn("b", cache)
        self.assertIn("c", cache)

    def test_helper_methods_do_not_change_stats_or_frequencies(self) -> None:
        cache = LFUCache(capacity=2)
        cache.put("a", 1)
        cache.put("b", 2)

        _ = len(cache)
        _ = "a" in cache
        _ = "missing" in cache
        _ = cache.keys()

        stats = cache.get_stats()
        self.assertEqual(stats["hits"], 0)
        self.assertEqual(stats["misses"], 0)
        self.assertEqual(stats["evictions"], 0)


if __name__ == "__main__":
    unittest.main()

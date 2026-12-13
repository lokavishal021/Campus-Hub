"""Unit tests for the unified CacheManager."""

from concurrent.futures import ThreadPoolExecutor
import unittest

from app.cache import CacheAlgorithm, CacheManager, CachePolicy


class TestCacheManager(unittest.TestCase):
    """Test suite covering CacheManager operations, switching, and validation."""

    def test_defaults_and_available_algorithms(self) -> None:
        manager = CacheManager()

        self.assertEqual(manager.algorithm, "LRU")
        self.assertEqual(manager.capacity, 100)
        self.assertEqual(manager.available_algorithms(), ("FIFO", "LRU", "LFU"))
        self.assertEqual(len(manager), 0)
        self.assertIsInstance(manager._cache, CachePolicy)

    def test_initialization_normalizes_algorithm_names_and_enums(self) -> None:
        cases = [
            ("fifo", 4, "FIFO"),
            (" lru ", 5, "LRU"),
            ("LfU", 6, "LFU"),
            (CacheAlgorithm.FIFO, 2, "FIFO"),
            (CacheAlgorithm.LRU, 3, "LRU"),
            (CacheAlgorithm.LFU, 7, "LFU"),
        ]
        for raw_algorithm, capacity, expected in cases:
            with self.subTest(algorithm=raw_algorithm, capacity=capacity):
                manager = CacheManager(algorithm=raw_algorithm, capacity=capacity)
                self.assertEqual(manager.algorithm, expected)
                self.assertEqual(manager.capacity, capacity)
                self.assertEqual(manager.get_stats()["algorithm"], expected)

    def test_invalid_algorithm_raises_errors(self) -> None:
        for bad_name in ("", "   ", "ARC", "RANDOM"):
            with self.subTest(algorithm=bad_name):
                with self.assertRaises(ValueError):
                    CacheManager(algorithm=bad_name, capacity=2)

        for wrong_type in (None, 123, ["LRU"], True):
            with self.subTest(algorithm=wrong_type):
                with self.assertRaises(TypeError):
                    CacheManager(algorithm=wrong_type, capacity=2)  # type: ignore[arg-type]

    def test_invalid_capacity_raises_errors(self) -> None:
        for bad_value in (0, -1, -25):
            with self.subTest(capacity=bad_value):
                with self.assertRaises(ValueError):
                    CacheManager(algorithm="LRU", capacity=bad_value)

        for wrong_type in (True, False, 2.5, "5", None):
            with self.subTest(capacity=wrong_type):
                with self.assertRaises(TypeError):
                    CacheManager(algorithm="LRU", capacity=wrong_type)  # type: ignore[arg-type]

    def test_basic_crud_stats_and_none_value_handling(self) -> None:
        manager = CacheManager(algorithm="FIFO", capacity=3)
        manager.put("resource:1", {"title": "OS Notes"})
        manager.put("nullable", None)

        self.assertIn("resource:1", manager)
        self.assertIn("nullable", manager)
        self.assertEqual(len(manager), 2)

        self.assertEqual(manager.get("resource:1"), {"title": "OS Notes"})
        self.assertIsNone(manager.get("nullable", "fallback-unused"))
        self.assertEqual(manager.get("missing", "fallback"), "fallback")

        stats = manager.get_stats()
        self.assertEqual(stats["algorithm"], "FIFO")
        self.assertEqual(stats["hits"], 2)
        self.assertEqual(stats["misses"], 1)
        self.assertEqual(stats["size"], 2)

        # Mutating returned stats dict must not affect internal stats.
        stats["hits"] = 999
        self.assertEqual(manager.get_stats()["hits"], 2)

        self.assertTrue(manager.delete("nullable"))
        self.assertFalse(manager.delete("nullable"))
        self.assertNotIn("nullable", manager)

        manager.clear()
        self.assertEqual(len(manager), 0)
        self.assertEqual(manager.keys(), [])
        self.assertEqual(manager.get_stats()["hits"], 0)
        self.assertEqual(manager.get_stats()["misses"], 0)

    def test_delegates_eviction_behavior_for_fifo_lru_and_lfu(self) -> None:
        # FIFO ignores get() recency when evicting.
        fifo = CacheManager(algorithm="FIFO", capacity=2)
        fifo.put("a", 1)
        fifo.put("b", 2)
        fifo.get("a")
        fifo.put("c", 3)
        self.assertNotIn("a", fifo)
        self.assertIn("b", fifo)
        self.assertIn("c", fifo)

        # LRU refreshes recency on get().
        lru = CacheManager(algorithm="LRU", capacity=2)
        lru.put("a", 1)
        lru.put("b", 2)
        lru.get("a")
        lru.put("c", 3)
        self.assertIn("a", lru)
        self.assertNotIn("b", lru)
        self.assertIn("c", lru)

        # LFU evicts lowest frequency key.
        lfu = CacheManager(algorithm="LFU", capacity=2)
        lfu.put("a", 1)
        lfu.put("b", 2)
        lfu.get("a")
        lfu.get("a")
        lfu.get("b")
        lfu.put("c", 3)
        self.assertIn("a", lfu)
        self.assertNotIn("b", lfu)
        self.assertIn("c", lfu)

    def test_get_or_load_caches_hits_misses_none_and_validates_loader(self) -> None:
        manager = CacheManager(algorithm="LRU", capacity=2)
        calls = 0

        def load_item() -> dict[str, str]:
            nonlocal calls
            calls += 1
            return {"id": "doc-1"}

        self.assertEqual(manager.get_or_load("doc-1", load_item), {"id": "doc-1"})
        self.assertEqual(manager.get_or_load("doc-1", load_item), {"id": "doc-1"})
        self.assertEqual(calls, 1)

        stats = manager.get_stats()
        self.assertEqual(stats["misses"], 1)
        self.assertEqual(stats["hits"], 1)

        # None returned by loader is cached and does not re-trigger loader.
        none_calls = 0

        def load_none() -> None:
            nonlocal none_calls
            none_calls += 1
            return None

        self.assertIsNone(manager.get_or_load("empty-key", load_none))
        self.assertIsNone(manager.get_or_load("empty-key", load_none))
        self.assertEqual(none_calls, 1)

        # Exceptions from loader must propagate without caching anything.
        def failing_loader() -> str:
            raise RuntimeError("db unavailable")

        with self.assertRaises(RuntimeError):
            manager.get_or_load("broken", failing_loader)
        self.assertNotIn("broken", manager)

        with self.assertRaises(TypeError):
            manager.get_or_load("bad", "not-callable")  # type: ignore[arg-type]

    def test_switch_algorithm_without_and_with_preserve_entries(self) -> None:
        manager = CacheManager(algorithm="FIFO", capacity=3)
        manager.put("k1", "v1")
        manager.put("k2", "v2")
        manager.get("k1")

        # Default switch clears entries and resets stats.
        manager.switch_algorithm("LRU")
        self.assertEqual(manager.algorithm, "LRU")
        self.assertEqual(manager.capacity, 3)
        self.assertEqual(len(manager), 0)
        self.assertEqual(manager.get_stats()["hits"], 0)

        # Populate LRU, touch k1 so k2 becomes least recently used, then migrate.
        manager.put("k1", "v1")
        manager.put("k2", "v2")
        manager.put("k3", "v3")
        manager.get("k1")  # LRU order is now k2 (oldest), k3, k1 (newest).

        manager.switch_algorithm("LFU", capacity=2, preserve_entries=True)
        self.assertEqual(manager.algorithm, "LFU")
        self.assertEqual(manager.capacity, 2)
        self.assertEqual(len(manager), 2)
        self.assertNotIn("k2", manager)
        self.assertEqual(manager.get("k3"), "v3")
        self.assertEqual(manager.get("k1"), "v1")

    def test_switch_algorithm_error_preserves_existing_state(self) -> None:
        manager = CacheManager(algorithm="LRU", capacity=2)
        manager.put("a", 1)
        manager.get("a")

        with self.assertRaises(ValueError):
            manager.switch_algorithm("INVALID", preserve_entries=True)

        with self.assertRaises(ValueError):
            manager.switch_algorithm("FIFO", capacity=0, preserve_entries=True)

        self.assertEqual(manager.algorithm, "LRU")
        self.assertEqual(manager.capacity, 2)
        self.assertEqual(manager.get("a"), 1)
        self.assertEqual(manager.get_stats()["hits"], 2)

    def test_set_capacity_with_and_without_preserving_entries(self) -> None:
        manager = CacheManager(algorithm="FIFO", capacity=3)
        manager.put("a", 1)
        manager.put("b", 2)
        manager.put("c", 3)

        manager.set_capacity(2, preserve_entries=True)
        self.assertEqual(manager.capacity, 2)
        self.assertEqual(manager.keys(), ["b", "c"])
        self.assertEqual(manager.get("b"), 2)
        self.assertEqual(manager.get("c"), 3)

        manager.set_capacity(5, preserve_entries=False)
        self.assertEqual(manager.capacity, 5)
        self.assertEqual(len(manager), 0)

        with self.assertRaises(TypeError):
            manager.set_capacity(True)  # type: ignore[arg-type]
        self.assertEqual(manager.capacity, 5)

    def test_thread_safety_under_concurrent_access(self) -> None:
        manager = CacheManager(algorithm="LRU", capacity=50)

        def worker(worker_id: int) -> None:
            for i in range(25):
                key = f"w{worker_id}:{i}"
                manager.put(key, i)
                _ = manager.get(key)
                _ = manager.get_or_load(f"shared:{i % 10}", lambda i=i: i)

        with ThreadPoolExecutor(max_workers=6) as executor:
            futures = [executor.submit(worker, idx) for idx in range(6)]
            for future in futures:
                future.result()

        stats = manager.get_stats()
        self.assertLessEqual(len(manager), 50)
        self.assertGreater(stats["hits"], 0)


if __name__ == "__main__":
    unittest.main()

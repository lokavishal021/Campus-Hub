"""Unit tests for Pydantic schemas and CacheService using mocked repositories."""

from copy import deepcopy
import unittest

from pydantic import ValidationError

from app.schemas import (
    Announcement,
    BenchmarkRequest,
    CacheEvent,
    CachePolicyUpdate,
    CacheSimulationRequest,
    CacheStats,
    Resource,
    ResourceCreate,
    ResourceResponse,
    Subject,
    TimetableEntry,
)
from app.services.cache_service import CacheService


class _MockResourceRepository:
    """In-memory mock matching MongoRepository's resource lookup and update API."""

    def __init__(self, initial_docs: list[dict] | None = None) -> None:
        self._docs: list[dict] = deepcopy(initial_docs or [])
        self.get_calls: list[str] = []
        self.update_calls: list[tuple[str, dict]] = []

    def get_resource(self, id_or_key: str) -> dict | None:
        self.get_calls.append(id_or_key)
        for doc in self._docs:
            if doc.get("id") == id_or_key or doc.get("cacheKey") == id_or_key:
                return deepcopy(doc)
        return None

    def update_resource(self, id_or_key: str, data: dict) -> bool:
        self.update_calls.append((id_or_key, deepcopy(data)))
        for doc in self._docs:
            if doc.get("id") == id_or_key or doc.get("cacheKey") == id_or_key:
                doc.update(deepcopy(data))
                return True
        return False


def _sample_docs() -> list[dict]:
    return [
        {
            "id": "65f000000000000000000001",
            "cacheKey": "CN_UNIT1",
            "title": "Computer Networks — Unit 1",
            "subject": "Computer Networks",
            "subjectCode": "CS401",
            "semester": "Sem 4",
            "unit": "Unit 1",
            "type": "Notes",
            "fileType": "PDF",
            "fileSize": "2.4 MB",
            "pages": 34,
            "author": "Prof. K. Sharma",
            "uploadedAt": "2026-10-12",
            "accessCount": 10,
            "tags": ["OSI", "TCP/IP"],
            "description": "OSI and TCP/IP layers.",
            "fileUrl": "http://localhost:8000/uploads/cn_u1.pdf",
        },
        {
            "id": "65f000000000000000000002",
            "cacheKey": "AI_UNIT1",
            "title": "Artificial Intelligence — Unit 1",
            "subject": "Artificial Intelligence",
            "subjectCode": "CS502",
            "semester": "Sem 5",
            "unit": "Unit 1",
            "type": "Notes",
            "fileType": "PDF",
            "fileSize": "2.8 MB",
            "pages": 29,
            "author": "Dr. R. Nair",
            "uploadedAt": "2026-11-02",
            "accessCount": 20,
            "tags": ["A*"],
            "description": "Heuristic search.",
            "fileUrl": "http://localhost:8000/uploads/ai_u1.pdf",
        },
        {
            "id": "65f000000000000000000003",
            "cacheKey": "OS_PYQ25",
            "title": "Operating Systems — PYQ",
            "subject": "Operating Systems",
            "subjectCode": "CS402",
            "semester": "Sem 4",
            "unit": "All Units",
            "type": "Question Paper",
            "fileType": "PDF",
            "fileSize": "3.7 MB",
            "pages": 52,
            "author": "Exam Cell",
            "uploadedAt": "2026-11-18",
            "accessCount": 30,
            "tags": ["PYQ"],
            "description": "Previous year papers.",
            "fileUrl": "http://localhost:8000/uploads/os_pyq.pdf",
        },
    ]


class TestPydanticSchemas(unittest.TestCase):
    """Verify request/response schema validation and serialization."""

    def test_resource_and_campus_schemas(self) -> None:
        created_from_json_tags = ResourceCreate(
            title="  CN Unit 1  ",
            subject=" Computer Networks ",
            tags='["OSI", "TCP/IP"]',  # type: ignore[arg-type]
        )
        self.assertEqual(created_from_json_tags.title, "CN Unit 1")
        self.assertEqual(created_from_json_tags.subject, "Computer Networks")
        self.assertEqual(created_from_json_tags.tags, ["OSI", "TCP/IP"])

        created_from_csv_tags = ResourceCreate(
            title="OS Notes",
            subject="Operating Systems",
            tags="Paging, Deadlock",  # type: ignore[arg-type]
        )
        self.assertEqual(created_from_csv_tags.tags, ["Paging", "Deadlock"])

        with self.assertRaises(ValidationError):
            ResourceCreate(title="   ", subject="CS")

        res = Resource(**_sample_docs()[0], extra_db_field="preserved")
        self.assertEqual(res.cacheKey, "CN_UNIT1")
        self.assertEqual(res.extra_db_field, "preserved")  # type: ignore[attr-defined]

        evt = CacheEvent(
            step=1,
            key="CN_UNIT1",
            title="CN",
            policy="LRU",
            status="MISS",
            evictedKey=None,
            latencyMs=0.42,
            timestamp="12:00:00",
        )
        wrapped = ResourceResponse(resource=res, cacheEvent=evt)
        self.assertEqual(wrapped.cacheEvent.status, "MISS")  # type: ignore[union-attr]

        sub = Subject(id="s1", name="Computer Networks", code="CS401", semester="Sem 4")
        self.assertEqual(sub.code, "CS401")

        tt = TimetableEntry(
            id="TT_1",
            day="Monday",
            time="09:00 AM - 09:55 AM",
            subjectCode="CS401",
            subject="Computer Networks",
            room="Block C · 304",
            faculty="Prof. K. Sharma",
            type="Lecture",
        )
        self.assertEqual(tt.day, "Monday")

        ann = Announcement(
            id="ANN_1",
            title="Exam Notice",
            category="Exams",
            date="2026-12-12",
            priority="high",
            summary="Schedule released.",
            author="Exam Cell",
        )
        self.assertEqual(ann.priority, "high")

    def test_cache_and_benchmark_request_schemas(self) -> None:
        update = CachePolicyUpdate(policy=" lfu ", capacity=6)
        self.assertEqual(update.policy, "LFU")
        self.assertEqual(update.capacity, 6)

        with self.assertRaises(ValidationError):
            CachePolicyUpdate(policy="RANDOM", capacity=4)
        with self.assertRaises(ValidationError):
            CachePolicyUpdate(policy="LRU", capacity=True)  # type: ignore[arg-type]

        sim = CacheSimulationRequest(
            capacity=3,
            sequence=[" CN_UNIT1 ", " ", "AI_UNIT1"],
            policies=["fifo", "LRU", "fifo"],
        )
        self.assertEqual(sim.sequence, ["CN_UNIT1", "AI_UNIT1"])
        self.assertEqual(sim.policies, ["FIFO", "LRU"])

        with self.assertRaises(ValidationError):
            CacheSimulationRequest(capacity=3, sequence=["   "])

        bench = BenchmarkRequest()
        self.assertEqual(bench.capacity, 5)
        self.assertEqual(bench.requestCount, 600)
        with self.assertRaises(ValidationError):
            BenchmarkRequest(capacity=True)  # type: ignore[arg-type]

        stats = CacheStats(policy="LRU", capacity=4)
        self.assertEqual(stats.hitRate, 0.0)


class TestCacheService(unittest.TestCase):
    """Test CacheService integration with CacheManager and mocked repository."""

    def test_access_by_object_id_and_cache_key_hits_without_refetch(self) -> None:
        repo = _MockResourceRepository(_sample_docs())
        service = CacheService(repository=repo, default_policy="LRU", default_capacity=3)

        # First lookup by MongoDB ObjectId -> MISS, fetches from repo once.
        res1 = service.access_resource("65f000000000000000000001")
        self.assertIsNotNone(res1)
        assert res1 is not None
        self.assertEqual(res1.cacheEvent.status, "MISS")  # type: ignore[union-attr]
        self.assertEqual(res1.cacheEvent.key, "CN_UNIT1")  # type: ignore[union-attr]
        self.assertEqual(res1.resource.accessCount, 11)
        self.assertEqual(len(repo.get_calls), 1)

        # Second lookup by ObjectId -> HIT, does NOT call repo.get_resource.
        res2 = service.access_resource("65f000000000000000000001")
        assert res2 is not None
        self.assertEqual(res2.cacheEvent.status, "HIT")  # type: ignore[union-attr]
        self.assertEqual(res2.resource.accessCount, 12)
        self.assertEqual(len(repo.get_calls), 1)

        # Third lookup by cacheKey -> HIT, still does NOT call repo.get_resource.
        res3 = service.access_resource("CN_UNIT1")
        assert res3 is not None
        self.assertEqual(res3.cacheEvent.status, "HIT")  # type: ignore[union-attr]
        self.assertEqual(res3.resource.accessCount, 13)
        self.assertEqual(len(repo.get_calls), 1)

        stats = service.get_stats()
        self.assertEqual(stats.hits, 2)
        self.assertEqual(stats.misses, 1)
        self.assertEqual(stats.hitRate, 66.67)
        self.assertEqual(stats.entries[0].frequency, 3)

    def test_missing_resource_returns_none_without_polluting_cache(self) -> None:
        repo = _MockResourceRepository(_sample_docs())
        service = CacheService(repository=repo, default_policy="LRU", default_capacity=2)

        self.assertIsNone(service.access_resource("DOES_NOT_EXIST"))
        self.assertIsNone(service.access_resource("   "))

        stats = service.get_stats()
        self.assertEqual(stats.hits, 0)
        self.assertEqual(stats.misses, 0)
        self.assertEqual(stats.entries, [])
        self.assertEqual(stats.recentLogs, [])

    def test_fifo_lru_and_lfu_eviction_and_dashboard_entry_ordering(self) -> None:
        # FIFO: oldest inserted item is evicted and marked nextToEvict.
        fifo_service = CacheService(
            repository=_MockResourceRepository(_sample_docs()),
            default_policy="FIFO",
            default_capacity=2,
        )
        fifo_service.access_resource("CN_UNIT1")
        fifo_service.access_resource("AI_UNIT1")
        fifo_service.access_resource("CN_UNIT1")  # HIT does not move FIFO queue
        fifo_stats = fifo_service.get_stats()
        self.assertEqual([e.key for e in fifo_stats.entries], ["CN_UNIT1", "AI_UNIT1"])
        self.assertTrue(fifo_stats.entries[0].nextToEvict)
        self.assertFalse(fifo_stats.entries[1].nextToEvict)

        evict_evt = fifo_service.access_resource("OS_PYQ25")
        assert evict_evt is not None
        self.assertEqual(evict_evt.cacheEvent.evictedKey, "CN_UNIT1")  # type: ignore[union-attr]

        # LRU: MRU at index 0, LRU at last index with nextToEvict=True.
        lru_service = CacheService(
            repository=_MockResourceRepository(_sample_docs()),
            default_policy="LRU",
            default_capacity=2,
        )
        lru_service.access_resource("CN_UNIT1")
        lru_service.access_resource("AI_UNIT1")
        lru_service.access_resource("CN_UNIT1")  # Promotes CN_UNIT1 to MRU head
        lru_stats = lru_service.get_stats()
        self.assertEqual([e.key for e in lru_stats.entries], ["CN_UNIT1", "AI_UNIT1"])
        self.assertEqual(lru_stats.entries[0].recencyRank, 1)
        self.assertFalse(lru_stats.entries[0].nextToEvict)
        self.assertTrue(lru_stats.entries[1].nextToEvict)

        lru_evict = lru_service.access_resource("OS_PYQ25")
        assert lru_evict is not None
        self.assertEqual(lru_evict.cacheEvent.evictedKey, "AI_UNIT1")  # type: ignore[union-attr]

        # LFU: frequency tracked accurately without double-touch on hits.
        lfu_service = CacheService(
            repository=_MockResourceRepository(_sample_docs()),
            default_policy="LFU",
            default_capacity=2,
        )
        lfu_service.access_resource("CN_UNIT1")  # freq 1
        lfu_service.access_resource("CN_UNIT1")  # freq 2
        lfu_service.access_resource("AI_UNIT1")  # freq 1
        lfu_stats = lfu_service.get_stats()
        self.assertEqual(lfu_stats.entries[0].key, "CN_UNIT1")
        self.assertEqual(lfu_stats.entries[0].frequency, 2)
        self.assertEqual(lfu_stats.entries[1].key, "AI_UNIT1")
        self.assertEqual(lfu_stats.entries[1].frequency, 1)
        self.assertTrue(lfu_stats.entries[1].nextToEvict)

        lfu_evict = lfu_service.access_resource("OS_PYQ25")
        assert lfu_evict is not None
        self.assertEqual(lfu_evict.cacheEvent.evictedKey, "AI_UNIT1")  # type: ignore[union-attr]

    def test_policy_switch_capacity_change_reset_and_invalidate(self) -> None:
        repo = _MockResourceRepository(_sample_docs())
        service = CacheService(repository=repo, default_policy="LRU", default_capacity=3)
        service.access_resource("CN_UNIT1")
        service.access_resource("AI_UNIT1")
        self.assertEqual(len(service.get_stats().entries), 2)

        # Preserve entries when shrinking capacity.
        resized = service.set_capacity(1, preserve_entries=True)
        self.assertEqual(resized.capacity, 1)
        self.assertEqual([e.key for e in resized.entries], ["AI_UNIT1"])

        # Invalidate by ObjectId or cacheKey.
        self.assertTrue(service.invalidate_resource("65f000000000000000000002"))
        self.assertEqual(service.get_stats().entries, [])

        # Switch policy clears entries and resets counters.
        service.access_resource("CN_UNIT1")
        switched = service.set_policy("LFU", capacity=4)
        self.assertEqual(switched.policy, "LFU")
        self.assertEqual(switched.capacity, 4)
        self.assertEqual(switched.hits, 0)
        self.assertEqual(switched.misses, 0)
        self.assertEqual(switched.entries, [])
        self.assertEqual(switched.recentLogs, [])

        # Reset cache with new capacity.
        service.access_resource("CN_UNIT1")
        reset_stats = service.reset_cache(capacity=2)
        self.assertEqual(reset_stats.capacity, 2)
        self.assertEqual(reset_stats.entries, [])
        self.assertEqual(reset_stats.misses, 0)

    def test_simulate_sequence_does_not_mutate_live_cache(self) -> None:
        repo = _MockResourceRepository(_sample_docs())
        service = CacheService(repository=repo, default_policy="LRU", default_capacity=3)
        service.access_resource("CN_UNIT1")

        # PDF Example 1 + follow-up: A, B, A, C, A at capacity 2 -> FIFO has 1 hit, LRU has 2 hits.
        sim = service.simulate_sequence(
            ["CN_UNIT1", "CN_UNIT2", "CN_UNIT1", "AI_UNIT1", "CN_UNIT1"],
            capacity=2,
        )
        self.assertEqual(sim.capacity, 2)
        self.assertEqual(sim.totalRequests, 5)
        self.assertEqual(sim.results["FIFO"].hits, 1)
        self.assertEqual(sim.results["LRU"].hits, 2)
        self.assertEqual(sim.results["FIFO"].trace[3].evicted, "CN_UNIT1")
        self.assertEqual(sim.results["LRU"].trace[3].evicted, "CN_UNIT2")
        self.assertTrue(len(sim.results["LRU"].trace[1].state) == 2)

        # Live cache remains untouched.
        live = service.get_stats()
        self.assertEqual(live.capacity, 3)
        self.assertEqual([e.key for e in live.entries], ["CN_UNIT1"])


if __name__ == "__main__":
    unittest.main()

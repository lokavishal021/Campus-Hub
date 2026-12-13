"""Unit and route tests for Cache Intelligence, Simulation, and Benchmark endpoints."""

from copy import deepcopy
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from pydantic import ValidationError

from app.api.dependencies import get_benchmark_service, get_cache_service, get_resource_service
from app.api.routes.cache import (
    get_cache_stats,
    get_default_benchmarks,
    reset_cache,
    run_benchmarks,
    simulate_cache,
    update_cache_policy,
)
from app.api.routes.resources import get_resource
from app.main import create_app
from app.schemas.cache import (
    BenchmarkRequest,
    CachePolicyUpdate,
    CacheResetRequest,
    CacheSimulationRequest,
)
from app.services.cache_service import CacheService


class _InMemoryResourceRepo:
    """Minimal in-memory repository for testing Cache Intelligence endpoints."""

    def __init__(self) -> None:
        self.docs = {
            "A": {
                "id": "65f200000000000000000001",
                "cacheKey": "A",
                "title": "Resource A",
                "subject": "Computer Networks",
                "accessCount": 0,
            },
            "B": {
                "id": "65f200000000000000000002",
                "cacheKey": "B",
                "title": "Resource B",
                "subject": "Operating Systems",
                "accessCount": 0,
            },
            "C": {
                "id": "65f200000000000000000003",
                "cacheKey": "C",
                "title": "Resource C",
                "subject": "DBMS",
                "accessCount": 0,
            },
        }

    def get_resource(self, id_or_key: str) -> dict | None:
        doc = self.docs.get(id_or_key)
        return deepcopy(doc) if doc else None

    def update_resource(self, id_or_key: str, data: dict) -> bool:
        for doc in self.docs.values():
            if doc["id"] == id_or_key or doc["cacheKey"] == id_or_key:
                doc.update(deepcopy(data))
                return True
        return False


class TestCacheAndBenchmarkEndpoints(unittest.TestCase):
    """Test Milestone 6.5 endpoints, validation, and benchmark behavior."""

    def _build_app(self, tmp_dir: Path, capacity: int = 2):
        repo = _InMemoryResourceRepo()
        cache_svc = CacheService(
            repository=repo,
            default_policy="LRU",
            default_capacity=capacity,
        )
        app = create_app(
            upload_dir=tmp_dir,
            repository=repo,
            cache_service=cache_svc,
        )
        req = SimpleNamespace(app=app)
        return (
            app,
            get_cache_service(req),  # type: ignore[arg-type]
            get_resource_service(req),  # type: ignore[arg-type]
            get_benchmark_service(req),  # type: ignore[arg-type]
        )

    def test_openapi_registers_all_cache_and_benchmark_routes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            app, _, _, _ = self._build_app(Path(tmp_dir))
            paths = app.openapi()["paths"]

            expected = (
                "/api/v1/health",
                "/api/resources",
                "/api/timetable",
                "/api/announcements",
                "/api/cache/stats",
                "/api/cache/policy",
                "/api/cache/reset",
                "/api/cache/simulate",
                "/api/benchmarks/run",
                "/api/benchmarks",
            )
            for route_path in expected:
                with self.subTest(path=route_path):
                    self.assertIn(route_path, paths)

    def test_cache_stats_policy_switch_and_reset_endpoints(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            _, cache_svc, res_svc, _ = self._build_app(Path(tmp_dir), capacity=2)

            initial = get_cache_stats(service=cache_svc)
            self.assertEqual(initial.policy, "LRU")
            self.assertEqual(initial.capacity, 2)
            self.assertEqual(initial.hitRate, 0.0)
            self.assertEqual(initial.entries, [])
            self.assertEqual(initial.recentLogs, [])

            # Populate LRU cache and verify all frontend entry fields.
            get_resource("A", service=res_svc)
            get_resource("B", service=res_svc)
            get_resource("A", service=res_svc)  # HIT promotes A to MRU head.
            get_resource("C", service=res_svc)  # MISS evicts B.

            stats = get_cache_stats(service=cache_svc)
            self.assertEqual(stats.policy, "LRU")
            self.assertEqual(stats.hits, 1)
            self.assertEqual(stats.misses, 3)
            self.assertEqual(stats.hitRate, 25.0)
            self.assertEqual(stats.evictions, 1)
            self.assertGreaterEqual(stats.avgLatencyMs, 0.01)
            self.assertEqual([e.key for e in stats.entries], ["C", "A"])
            self.assertEqual(stats.entries[0].recencyRank, 1)
            self.assertFalse(stats.entries[0].nextToEvict)
            self.assertEqual(stats.entries[1].recencyRank, 2)
            self.assertTrue(stats.entries[1].nextToEvict)
            self.assertEqual(stats.entries[1].title, "Resource A")
            self.assertEqual(stats.entries[1].frequency, 2)
            self.assertGreaterEqual(stats.entries[1].insertedOrder, 1)
            self.assertTrue(stats.entries[1].lastAccessed)
            self.assertEqual(len(stats.recentLogs), 4)
            self.assertEqual(stats.recentLogs[0].evictedKey, "B")

            # Switch policy to FIFO with capacity 3.
            switched = update_cache_policy(
                CachePolicyUpdate(policy="fifo", capacity=3),
                service=cache_svc,
            )
            self.assertEqual(switched.policy, "FIFO")
            self.assertEqual(switched.capacity, 3)
            self.assertEqual(switched.hits, 0)
            self.assertEqual(switched.entries, [])

            with self.assertRaises(ValidationError):
                CachePolicyUpdate(policy="INVALID", capacity=4)

            # Populate FIFO, then reset with new capacity.
            get_resource("A", service=res_svc)
            get_resource("B", service=res_svc)
            reset_default = reset_cache(payload=None, service=cache_svc)
            self.assertEqual(reset_default.capacity, 3)
            self.assertEqual(reset_default.entries, [])
            self.assertEqual(reset_default.recentLogs, [])

            reset_resized = reset_cache(
                payload=CacheResetRequest(capacity=5),
                service=cache_svc,
            )
            self.assertEqual(reset_resized.capacity, 5)
            self.assertEqual(reset_resized.policy, "FIFO")

    def test_simulate_endpoint_compares_policies_without_mutating_live_cache(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            _, cache_svc, res_svc, _ = self._build_app(Path(tmp_dir), capacity=4)
            get_resource("A", service=res_svc)

            sim_req = CacheSimulationRequest(
                capacity=3,
                sequence=["A", "B", "C", "A", "D"],
                policies=["FIFO", "LRU", "LFU"],
            )
            sim = simulate_cache(sim_req, service=cache_svc)

            self.assertEqual(sim.capacity, 3)
            self.assertEqual(sim.totalRequests, 5)
            self.assertEqual(set(sim.results.keys()), {"FIFO", "LRU", "LFU"})

            # In ["A", "B", "C", "A", "D"] with cap=3:
            # Step 4 ("A") is a HIT in all 3; Step 5 ("D") evicts "A" in FIFO,
            # evicts "B" in LRU and LFU.
            self.assertEqual(sim.results["FIFO"].hits, 1)
            self.assertEqual(sim.results["FIFO"].misses, 4)
            self.assertEqual(sim.results["FIFO"].evictions, 1)
            self.assertEqual(sim.results["FIFO"].trace[-1].evicted, "A")
            self.assertEqual(sim.results["LRU"].trace[-1].evicted, "B")
            self.assertEqual(sim.results["LFU"].trace[-1].evicted, "B")
            self.assertEqual(len(sim.results["LRU"].trace), 5)

            # Live CacheService must remain untouched.
            live = get_cache_stats(service=cache_svc)
            self.assertEqual(live.capacity, 4)
            self.assertEqual([e.key for e in live.entries], ["A"])

    def test_benchmark_endpoints_measure_recency_and_zipfian_workloads(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            _, _, _, bench_svc = self._build_app(Path(tmp_dir))

            res = run_benchmarks(
                BenchmarkRequest(capacity=5, requestCount=600),
                service=bench_svc,
            )
            self.assertEqual(res.capacity, 5)
            self.assertEqual(res.requestCount, 600)
            self.assertIn("recencyBiased", res.workloads)
            self.assertIn("zipfian", res.workloads)

            recency = res.workloads["recencyBiased"].metrics
            zipfian = res.workloads["zipfian"].metrics

            # Genuine measurements prove workload divergence:
            self.assertGreater(recency["LRU"].hitRate, recency["FIFO"].hitRate)
            self.assertGreater(zipfian["LFU"].hitRate, zipfian["FIFO"].hitRate)
            self.assertEqual(recency["LRU"].hits + recency["LRU"].misses, 600)
            self.assertEqual(zipfian["LFU"].hits + zipfian["LFU"].misses, 600)

            self.assertEqual(
                [p.capacity for p in res.capacityScaling],
                [2, 3, 4, 5, 6, 8, 10],
            )
            self.assertLessEqual(
                res.capacityScaling[0].zipfLFU,
                res.capacityScaling[-1].zipfLFU,
            )

            default_res = get_default_benchmarks(service=bench_svc)
            self.assertEqual(default_res.capacity, 5)
            self.assertEqual(
                default_res.workloads["zipfian"].metrics["LFU"].hits,
                zipfian["LFU"].hits,
            )


if __name__ == "__main__":
    unittest.main()

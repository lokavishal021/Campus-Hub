"""Unit and route tests for Cache Intelligence, Simulation, and Benchmark endpoints."""

from copy import deepcopy
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from pydantic import ValidationError

from app.api.dependencies import get_benchmark_service, get_cache_service, get_resource_service
from app.api.routes.cache import (
    compare_all_policies,
    get_all_cache_stats,
    get_cache_stats,
    get_default_benchmarks,
    get_memory_pressure_state,
    inject_memory_pressure_workload,
    optimize_memory_pressure_workload,
    reset_all_caches,
    reset_cache,
    reset_memory_pressure_demo,
    run_benchmarks,
    simulate_cache,
    update_cache_policy,
)
from app.api.routes.resources import get_resource
from app.main import create_app
from app.schemas.cache import (
    BenchmarkRequest,
    CacheCompareRequest,
    CachePolicyUpdate,
    CacheResetRequest,
    CacheSimulationRequest,
    MemoryPressureInjectRequest,
    MemoryPressureOptimizeRequest,
)
from app.services.benchmark_service import generate_large_policy_difference_workload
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
                "/api/cache/all-stats",
                "/api/cache/policy",
                "/api/cache/reset",
                "/api/cache/reset-all",
                "/api/cache/compare",
                "/api/cache/simulate",
                "/api/cache/memory-pressure",
                "/api/cache/memory-pressure/inject",
                "/api/cache/memory-pressure/optimize",
                "/api/cache/memory-pressure/reset",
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

    def test_policy_preservation_compare_all_and_reset_all(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            _, cache_svc, res_svc, _ = self._build_app(Path(tmp_dir), capacity=2)

            # Execute FIFO on A, B, A, C (capacity=2 -> 1 hit, 3 misses, 1 eviction of A)
            switched_fifo = update_cache_policy(
                payload=CachePolicyUpdate(policy="FIFO", capacity=2),
                service=cache_svc,
            )
            self.assertEqual(switched_fifo.policy, "FIFO")
            for key in ("A", "B", "A", "C"):
                get_resource(key, service=res_svc)

            fifo_stats = get_cache_stats(service=cache_svc)
            self.assertTrue(fifo_stats.hasExecuted)
            self.assertEqual(fifo_stats.hits, 1)
            self.assertEqual(fifo_stats.misses, 3)
            self.assertEqual(fifo_stats.evictions, 1)
            self.assertEqual(fifo_stats.sequence, ["A", "B", "A", "C"])
            self.assertEqual([e.key for e in fifo_stats.entries], ["B", "C"])

            # Switch to LRU at capacity 2 and execute B, A, B
            switched_lru = update_cache_policy(
                payload=CachePolicyUpdate(policy="LRU", capacity=2),
                service=cache_svc,
            )
            self.assertEqual(switched_lru.policy, "LRU")
            self.assertFalse(switched_lru.hasExecuted)
            for key in ("B", "A", "B"):
                get_resource(key, service=res_svc)

            # Switching back to FIFO must preserve FIFO's earlier results without wiping them
            fifo_restored = update_cache_policy(
                payload=CachePolicyUpdate(policy="FIFO", capacity=2),
                service=cache_svc,
            )
            self.assertTrue(fifo_restored.hasExecuted)
            self.assertEqual(fifo_restored.hits, 1)
            self.assertEqual(fifo_restored.misses, 3)
            self.assertEqual(fifo_restored.evictions, 1)
            self.assertEqual(fifo_restored.sequence, ["A", "B", "A", "C"])
            self.assertEqual([e.key for e in fifo_restored.entries], ["B", "C"])

            # Verify all-stats retains both executed policies and unexecuted LFU
            all_stats = get_all_cache_stats(service=cache_svc)
            self.assertEqual(all_stats.activePolicy, "FIFO")
            self.assertTrue(all_stats.policies["FIFO"].hasExecuted)
            self.assertTrue(all_stats.policies["LRU"].hasExecuted)
            self.assertEqual(all_stats.policies["LRU"].hits, 1)
            self.assertEqual(all_stats.policies["LRU"].misses, 2)
            self.assertEqual(all_stats.policies["LRU"].sequence, ["B", "A", "B"])
            self.assertFalse(all_stats.policies["LFU"].hasExecuted)
            self.assertEqual(all_stats.policies["LFU"].hits, 0)

            # Compare All executes FIFO, LRU, and LFU independently from empty caches
            seq = ["A", "B", "A", "C", "A", "D", "B", "C", "B"]
            compared = compare_all_policies(
                payload=CacheCompareRequest(capacity=2, sequence=seq),
                service=cache_svc,
            )
            self.assertEqual(compared.comparedSequence, seq)
            self.assertEqual(compared.capacity, 2)
            for policy_name in ("FIFO", "LRU", "LFU"):
                pol = compared.policies[policy_name]
                self.assertTrue(pol.hasExecuted)
                self.assertEqual(pol.capacity, 2)
                self.assertEqual(pol.sequence, seq)
                self.assertEqual(pol.hits + pol.misses, len(seq))
                self.assertEqual(len(pol.recentLogs), len(seq))
            # Verify genuine policy divergence from empty cache on the same sequence:
            self.assertNotEqual(
                (
                    compared.policies["FIFO"].hits,
                    compared.policies["LRU"].hits,
                    compared.policies["LFU"].hits,
                ),
                (0, 0, 0),
            )
            # In A,B,A,C,A,D,B,C,B (cap=2):
            # FIFO: misses on A,B,(hit A),C(evict A),A(evict B),D(evict C),B(evict A),C(evict D),B(hit) -> 2 hits
            # LRU: misses A,B,(hit A),C(evict B),A(hit),D(evict C),B(evict A),C(evict D),B(hit) -> 3 hits
            # LFU: misses A,B,(hit A:f=2),C(evict B),A(hit f=3),D(evict C),B(evict D),C(evict B),B(evict C) -> 2 hits
            self.assertEqual(compared.policies["FIFO"].hits, 2)
            self.assertEqual(compared.policies["LRU"].hits, 3)
            self.assertEqual(compared.policies["LFU"].hits, 2)
            self.assertEqual([e.key for e in compared.policies["LRU"].entries], ["B", "C"])
            self.assertEqual([e.key for e in compared.policies["LFU"].entries], ["A", "B"])

            # Reset All clears all three policy states and comparedSequence
            cleared = reset_all_caches(
                payload=CacheResetRequest(capacity=3),
                service=cache_svc,
            )
            self.assertEqual(cleared.capacity, 3)
            self.assertEqual(cleared.comparedSequence, [])
            for policy_name in ("FIFO", "LRU", "LFU"):
                pol = cleared.policies[policy_name]
                self.assertFalse(pol.hasExecuted)
                self.assertEqual(pol.capacity, 3)
                self.assertEqual(pol.hits, 0)
                self.assertEqual(pol.misses, 0)
                self.assertEqual(pol.evictions, 0)
                self.assertEqual(pol.entries, [])
                self.assertEqual(pol.recentLogs, [])
                self.assertEqual(pol.sequence, [])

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
            self.assertEqual(default_res.largeCapacity, 2)
            self.assertEqual(default_res.largeRequestCount, 10000)
            self.assertEqual(
                default_res.workloads["zipfian"].metrics["LFU"].hits,
                zipfian["LFU"].hits,
            )

    def test_large_policy_difference_benchmark_determinism_identity_and_divergence(self) -> None:
        seq_10k_a = generate_large_policy_difference_workload(10000)
        seq_10k_b = generate_large_policy_difference_workload(10000)
        self.assertEqual(len(seq_10k_a), 10000)
        self.assertEqual(seq_10k_a, seq_10k_b)
        self.assertEqual(set(seq_10k_a), {"A", "B", "C"})

        seq_50k = generate_large_policy_difference_workload(50000)
        self.assertEqual(len(seq_50k), 50000)
        self.assertEqual(set(seq_50k), {"A", "B", "C"})

        with self.assertRaises(ValidationError):
            BenchmarkRequest(largeRequestCount=50001)
        with self.assertRaises(ValidationError):
            BenchmarkRequest(largeRequestCount=True)  # type: ignore[arg-type]

        with tempfile.TemporaryDirectory() as tmp_dir:
            _, _, _, bench_svc = self._build_app(Path(tmp_dir))

            # Spy on CacheManager.get to prove all three policies receive identical sequences.
            from app.cache.manager import CacheManager

            recorded: dict[str, list[str]] = {"FIFO": [], "LRU": [], "LFU": []}
            orig_get = CacheManager.get

            def tracked_get(mgr: CacheManager, key: object, default: object = None) -> object:
                if mgr.capacity == 2 and str(key) in {"A", "B", "C"} and len(recorded[mgr.algorithm]) < 10000:
                    recorded[mgr.algorithm].append(str(key))
                return orig_get(mgr, key, default)

            with patch.object(CacheManager, "get", tracked_get):
                res_10k = run_benchmarks(
                    BenchmarkRequest(capacity=5, requestCount=600, largeCapacity=2, largeRequestCount=10000),
                    service=bench_svc,
                )

            self.assertEqual(recorded["FIFO"], seq_10k_a)
            self.assertEqual(recorded["LRU"], seq_10k_a)
            self.assertEqual(recorded["LFU"], seq_10k_a)

            self.assertIn("largePolicyDifference", res_10k.workloads)
            large_10k = res_10k.workloads["largePolicyDifference"]
            self.assertEqual(large_10k.capacity, 2)
            self.assertEqual(large_10k.requestCount, 10000)
            self.assertEqual(large_10k.keys, ["A", "B", "C"])

            for pol in ("FIFO", "LRU", "LFU"):
                m = large_10k.metrics[pol]
                self.assertEqual(m.hits + m.misses, 10000)
                self.assertGreater(m.evictions, 0)
                self.assertGreater(m.executionTimeMs, 0.0)
                self.assertAlmostEqual(m.hitRate + m.missRate, 100.0, delta=0.02)

            self.assertEqual(
                len({large_10k.metrics[p].hits for p in ("FIFO", "LRU", "LFU")}),
                3,
            )

            # Verify 50,000 request count also runs cleanly and diverges across all 3 policies.
            res_50k = run_benchmarks(
                BenchmarkRequest(largeCapacity=2, largeRequestCount=50000),
                service=bench_svc,
            )
            large_50k = res_50k.workloads["largePolicyDifference"]
            self.assertEqual(large_50k.requestCount, 50000)
            for pol in ("FIFO", "LRU", "LFU"):
                m = large_50k.metrics[pol]
                self.assertEqual(m.hits + m.misses, 50000)
                self.assertGreater(m.evictions, 0)
            self.assertEqual(
                len({large_50k.metrics[p].hits for p in ("FIFO", "LRU", "LFU")}),
                3,
            )

    def test_memory_pressure_enable_cache_optimize_compare_and_reset(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            _, cache_svc, res_svc, _ = self._build_app(Path(tmp_dir), capacity=3)

            # Pre-seed an interactive resource lookup to verify policy-preservation state stays intact.
            get_resource("A", service=res_svc)
            before_interactive = get_all_cache_stats(service=cache_svc)

            # Optimizing before injecting a dataset fails cleanly with HTTP 400.
            with self.assertRaises(HTTPException) as exc_ctx:
                optimize_memory_pressure_workload(
                    payload=MemoryPressureOptimizeRequest(action="enable_cache"),
                    service=cache_svc,
                )
            self.assertEqual(exc_ctx.exception.status_code, 400)

            # 1. Inject large dataset triggering memory pressure against 64 MB limit.
            injected = inject_memory_pressure_workload(
                payload=MemoryPressureInjectRequest(
                    datasetSize=10000,
                    memoryLimitMb=64.0,
                    cacheCapacity=16,
                    policy="LRU",
                ),
                service=cache_svc,
            )
            self.assertEqual(injected.status, "PRESSURE_DETECTED")
            self.assertEqual(injected.memoryStatus, "EXCEEDED")
            self.assertEqual(injected.cacheStatus, "DISABLED")
            self.assertTrue(injected.memoryExceeded)
            self.assertEqual(
                injected.errorMessage,
                "Memory Limit Exceeded — Unable to process workload without optimization.",
            )
            self.assertGreater(injected.memoryUsageBeforeMb, injected.memoryLimitMb)
            self.assertIsNone(injected.memoryUsageAfterMb)
            self.assertIsNone(injected.activeResult)

            # 2. Scenario A: Enable Cache Memory resolves error after chunked processing completes.
            enabled = optimize_memory_pressure_workload(
                payload=MemoryPressureOptimizeRequest(action="enable_cache"),
                service=cache_svc,
            )
            self.assertEqual(enabled.status, "CACHE_ENABLED")
            self.assertEqual(enabled.memoryStatus, "OPTIMIZED")
            self.assertEqual(enabled.cacheStatus, "ENABLED")
            self.assertFalse(enabled.memoryExceeded)
            self.assertEqual(enabled.errorMessage, "")
            self.assertIsNotNone(enabled.memoryUsageAfterMb)
            self.assertLessEqual(enabled.memoryUsageAfterMb or 999.0, enabled.memoryLimitMb)
            self.assertLess(enabled.memoryUsageAfterMb or 999.0, enabled.memoryUsageBeforeMb)
            self.assertIsNotNone(enabled.activeResult)
            if enabled.activeResult is not None:
                self.assertEqual(enabled.activeResult.processedRequests, 10000)
                self.assertEqual(
                    enabled.activeResult.hits + enabled.activeResult.misses,
                    10000,
                )
                self.assertGreater(enabled.activeResult.evictions, 0)
                self.assertLessEqual(len(enabled.activeResult.retainedKeys), 16)

            # 3. Scenario B: Compare all 3 policies on identical workload & capacity.
            compared = optimize_memory_pressure_workload(
                payload=MemoryPressureOptimizeRequest(
                    action="compare_all",
                    policy="LFU",
                    cacheCapacity=16,
                ),
                service=cache_svc,
            )
            self.assertEqual(compared.status, "OPTIMIZED")
            self.assertEqual(compared.cacheStatus, "OPTIMIZED")
            self.assertEqual(compared.selectedPolicy, "LFU")
            self.assertEqual(set(compared.policyComparisons.keys()), {"FIFO", "LRU", "LFU"})

            for pol in ("FIFO", "LRU", "LFU"):
                outcome = compared.policyComparisons[pol]
                self.assertEqual(outcome.cacheCapacity, 16)
                self.assertEqual(outcome.processedRequests, 10000)
                self.assertEqual(outcome.hits + outcome.misses, 10000)
                self.assertGreater(outcome.evictions, 0)
                self.assertLessEqual(len(outcome.retainedKeys), 16)

            # Verify FIFO, LRU, and LFU produce distinct hit counts on the exact same workload.
            self.assertEqual(
                len({compared.policyComparisons[p].hits for p in ("FIFO", "LRU", "LFU")}),
                3,
            )

            # Interactive policy preservation telemetry must remain untouched by memory demo.
            after_interactive = get_all_cache_stats(service=cache_svc)
            self.assertEqual(after_interactive.policies["LRU"].hits, before_interactive.policies["LRU"].hits)
            self.assertEqual(after_interactive.policies["LRU"].entries[0].key, "A")

            # 4. If even bounded cache + chunk buffer exceeds limit, error stays active (no fake clear).
            tight = inject_memory_pressure_workload(
                payload=MemoryPressureInjectRequest(
                    datasetSize=5000,
                    memoryLimitMb=5.0,
                    cacheCapacity=64,
                    policy="FIFO",
                ),
                service=cache_svc,
            )
            self.assertTrue(tight.memoryExceeded)
            failed_opt = optimize_memory_pressure_workload(
                payload=MemoryPressureOptimizeRequest(action="optimize_policy", policy="FIFO", cacheCapacity=64),
                service=cache_svc,
            )
            self.assertEqual(failed_opt.status, "OPTIMIZATION_FAILED")
            self.assertEqual(failed_opt.memoryStatus, "EXCEEDED")
            self.assertTrue(failed_opt.memoryExceeded)
            self.assertIn("Memory Limit Exceeded", failed_opt.errorMessage)
            self.assertIsNone(failed_opt.activeResult)

            # 5. Reset Demo clears state back to IDLE.
            reset_state = reset_memory_pressure_demo(service=cache_svc)
            self.assertEqual(reset_state.status, "IDLE")
            self.assertEqual(reset_state.memoryStatus, "IDLE")
            self.assertEqual(reset_state.cacheStatus, "DISABLED")
            self.assertEqual(reset_state.datasetSize, 0)
            self.assertFalse(reset_state.memoryExceeded)
            self.assertEqual(reset_state.errorMessage, "")
            self.assertEqual(reset_state.policyComparisons, {})
            self.assertEqual(get_memory_pressure_state(service=cache_svc).status, "IDLE")


if __name__ == "__main__":
    unittest.main()

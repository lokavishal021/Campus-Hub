"""End-to-end integration tests across upload, cache, simulation, benchmarks, and campus feeds."""

from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from fastapi import HTTPException
from pydantic import ValidationError
from starlette.responses import FileResponse
from starlette.staticfiles import StaticFiles

from app.api.dependencies import (
    get_benchmark_service,
    get_cache_service,
    get_campus_service,
    get_resource_service,
)
from app.api.routes.cache import (
    get_cache_stats,
    reset_cache,
    run_benchmarks,
    simulate_cache,
    update_cache_policy,
)
from app.api.routes.campus import get_announcements, get_timetable
from app.api.routes.health import health_check
from app.api.routes.resources import get_resource, list_resources, upload_resource
from app.core.config import Settings
from app.main import create_app
from app.schemas.cache import (
    BenchmarkRequest,
    CachePolicyUpdate,
    CacheResetRequest,
    CacheSimulationRequest,
)
from app.services.cache_service import CacheService
from tests.test_resource_campus_endpoints import (
    _FakeUploadFile,
    _InMemoryCampusRepository,
    _run_coro_sync,
)


class TestEndToEndBackendIntegration(unittest.TestCase):
    """Full flow verification using mocked MongoDB repositories (no Atlas writes)."""

    def test_cors_defaults_cover_localhost_and_127_vite_origins(self) -> None:
        cfg = Settings()
        self.assertIn("http://localhost:5173", cfg.CORS_ORIGINS)
        self.assertIn("http://127.0.0.1:5173", cfg.CORS_ORIGINS)

    def test_complete_portal_and_cache_analyzer_flow(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            repo = _InMemoryCampusRepository()
            cache_svc = CacheService(
                repository=repo,
                default_policy="LRU",
                default_capacity=2,
            )
            app = create_app(
                upload_dir=tmp_path,
                base_url="http://localhost:8000",
                repository=repo,
                cache_service=cache_svc,
            )
            req = SimpleNamespace(app=app)
            res_service = get_resource_service(req)  # type: ignore[arg-type]
            campus_service = get_campus_service(req)  # type: ignore[arg-type]
            live_cache_service = get_cache_service(req)  # type: ignore[arg-type]
            bench_service = get_benchmark_service(req)  # type: ignore[arg-type]

            # 1. Health endpoint & campus feeds
            self.assertEqual(health_check()["status"], "ok")
            tt = get_timetable(service=campus_service)
            ann = get_announcements(service=campus_service)
            self.assertEqual(len(tt.classes), 1)
            self.assertEqual(len(ann.announcements), 1)

            # 2. Upload a real PDF and verify StaticFiles serves it cleanly
            pdf_bytes = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n"
            uploaded = _run_coro_sync(
                upload_resource(
                    file=_FakeUploadFile("DBMS BCNF Notes.pdf", pdf_bytes),  # type: ignore[arg-type]
                    title="DBMS Normalization Notes",
                    subject="Database Management Systems",
                    subjectCode="CS403",
                    semester="Sem 4",
                    unit="Unit 1",
                    type="Notes",
                    author="Prof. M. Iyer",
                    description="BCNF and 3NF",
                    tags='["BCNF", "3NF"]',
                    service=res_service,
                )
            )
            uploaded_res = uploaded.resource  # type: ignore[attr-defined]
            stored_name = uploaded_res.fileUrl.rsplit("/", 1)[-1]

            mount = next(r for r in app.routes if getattr(r, "path", None) == "/uploads")
            static_app = mount.app
            self.assertIsInstance(static_app, StaticFiles)
            full_path, stat_result = static_app.lookup_path(stored_name)
            self.assertIsNotNone(stat_result)
            file_resp = static_app.file_response(
                full_path,
                stat_result,  # type: ignore[arg-type]
                scope={"type": "http", "method": "GET", "headers": []},
            )
            self.assertIsInstance(file_resp, FileResponse)
            self.assertEqual(file_resp.status_code, 200)
            self.assertEqual(file_resp.media_type, "application/pdf")

            # 3. List & filter resources including newly uploaded resource
            listed = list_resources(
                subject="Database Management Systems",
                semester="Sem 4",
                unit="Unit 1",
                type="Notes",
                search="BCNF",
                sort="recent",
                service=res_service,
            )
            self.assertEqual([r.id for r in listed.resources], [uploaded_res.id])

            # 4. Access uploaded resource by id (MISS) then by cacheKey (HIT)
            miss_resp = get_resource(uploaded_res.id, service=res_service)
            self.assertEqual(miss_resp.cacheEvent.status, "MISS")  # type: ignore[union-attr]
            hit_resp = get_resource(uploaded_res.cacheKey, service=res_service)
            self.assertEqual(hit_resp.cacheEvent.status, "HIT")  # type: ignore[union-attr]

            # 5. Access 2 more resources at capacity=2 -> triggers eviction
            get_resource("CN_UNIT1", service=res_service)
            evict_resp = get_resource("OS_PYQ25", service=res_service)
            self.assertEqual(evict_resp.cacheEvent.evictedKey, uploaded_res.cacheKey)  # type: ignore[union-attr]

            stats = get_cache_stats(service=live_cache_service)
            self.assertEqual(stats.policy, "LRU")
            self.assertEqual(stats.hits, 1)
            self.assertEqual(stats.misses, 3)
            self.assertEqual(stats.evictions, 1)
            self.assertEqual(stats.hitRate, 25.0)
            self.assertEqual([e.key for e in stats.entries], ["OS_PYQ25", "CN_UNIT1"])
            self.assertTrue(stats.entries[1].nextToEvict)

            # 6. Switch policy to LFU & reset
            switched = update_cache_policy(
                CachePolicyUpdate(policy="LFU", capacity=3),
                service=live_cache_service,
            )
            self.assertEqual(switched.policy, "LFU")
            self.assertEqual(switched.capacity, 3)
            self.assertEqual(switched.entries, [])

            get_resource("CN_UNIT1", service=res_service)
            reset_done = reset_cache(
                payload=CacheResetRequest(capacity=4),
                service=live_cache_service,
            )
            self.assertEqual(reset_done.capacity, 4)
            self.assertEqual(reset_done.entries, [])

            # 7. Run isolated simulation & benchmarks (without altering live cache)
            sim = simulate_cache(
                CacheSimulationRequest(
                    capacity=2,
                    sequence=["CN_UNIT1", "OS_PYQ25", "CN_UNIT1", uploaded_res.cacheKey],
                    policies=["FIFO", "LRU", "LFU"],
                ),
                service=live_cache_service,
            )
            self.assertEqual(sim.totalRequests, 4)
            self.assertEqual(sim.results["FIFO"].trace[-1].evicted, "CN_UNIT1")
            self.assertEqual(sim.results["LRU"].trace[-1].evicted, "OS_PYQ25")
            self.assertEqual(get_cache_stats(service=live_cache_service).entries, [])

            bench = run_benchmarks(
                BenchmarkRequest(capacity=5, requestCount=600),
                service=bench_service,
            )
            self.assertGreater(
                bench.workloads["recencyBiased"].metrics["LRU"].hitRate,
                bench.workloads["recencyBiased"].metrics["FIFO"].hitRate,
            )
            self.assertGreater(
                bench.workloads["zipfian"].metrics["LFU"].hitRate,
                bench.workloads["zipfian"].metrics["FIFO"].hitRate,
            )
            self.assertTrue(all(hasattr(p, "zipfLFU") for p in bench.capacityScaling))

            # 8. Error handling checks
            with self.assertRaises(HTTPException) as not_found_ctx:
                get_resource("MISSING_RESOURCE_KEY", service=res_service)
            self.assertEqual(not_found_ctx.exception.status_code, 404)

            with self.assertRaises(HTTPException) as bad_upload_ctx:
                _run_coro_sync(
                    upload_resource(
                        file=_FakeUploadFile("bad.pdf", b"not-pdf"),  # type: ignore[arg-type]
                        title="Bad",
                        subject="CS",
                        service=res_service,
                    )
                )
            self.assertEqual(bad_upload_ctx.exception.status_code, 400)

            with self.assertRaises(ValidationError):
                CachePolicyUpdate(policy="INVALID", capacity=4)
            with self.assertRaises(ValidationError):
                CacheSimulationRequest(capacity=2, sequence=[""])


if __name__ == "__main__":
    unittest.main()

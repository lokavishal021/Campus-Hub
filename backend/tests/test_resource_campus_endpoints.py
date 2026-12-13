"""Unit and route tests for resource, timetable, and announcement endpoints."""

from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from fastapi import HTTPException
from pymongo.errors import PyMongoError
from starlette.staticfiles import StaticFiles

from app.api.dependencies import get_campus_service, get_resource_service
from app.api.routes.campus import get_announcements, get_timetable
from app.api.routes.health import health_check
from app.api.routes.resources import get_resource, list_resources, upload_resource
from app.interfaces import mongo_repository
from app.main import create_app
from app.services.cache_service import CacheService


class _FakeUploadFile:
    """Minimal in-memory UploadFile stand-in for coroutine route testing."""

    def __init__(
        self,
        filename: str,
        content: bytes,
        content_type: str = "application/pdf",
    ) -> None:
        self.filename = filename
        self._content = content
        self.content_type = content_type

    async def read(self) -> bytes:
        return self._content


def _run_coro_sync(coro: object) -> object:
    """Execute an async handler that awaits only non-blocking in-memory coroutines."""
    try:
        coro.send(None)  # type: ignore[attr-defined]
    except StopIteration as stop:
        return stop.value
    raise AssertionError("Coroutine unexpectedly yielded to an event loop.")


class _InMemoryCampusRepository:
    """Mocked repository mimicking MongoRepository normalization and queries."""

    def __init__(self) -> None:
        self.resources: list[dict] = [
            {
                "_id": "65f100000000000000000001",
                "id": "65f100000000000000000001",
                "cacheKey": "CN_UNIT1",
                "title": "Computer Networks — Unit 1",
                "subject": "Computer Networks",
                "subjectCode": "CS401",
                "semester": 4,
                "unit": 1,
                "type": "Notes",
                "fileType": "PDF",
                "fileSize": "2.4 MB",
                "pages": 34,
                "author": "Prof. K. Sharma",
                "uploadedAt": "2026-10-12",
                "accessCount": 148,
                "tags": ["OSI", "TCP/IP"],
                "description": "OSI and TCP/IP layers.",
                "fileUrl": "http://localhost:8000/uploads/cn_u1.pdf",
            },
            {
                "_id": "65f100000000000000000002",
                "id": "65f100000000000000000002",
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
                "accessCount": 264,
                "tags": ["PYQ"],
                "description": "University past papers.",
                "fileUrl": "http://localhost:8000/uploads/os_pyq.pdf",
            },
        ]
        self.timetable: list[dict] = [
            {
                "id": "TT_1",
                "day": "Monday",
                "day_order": 1,
                "time": "09:00 AM - 09:55 AM",
                "subject_code": "CS401",
                "subject": "Computer Networks",
                "room": "Block C · 304",
                "faculty": "Prof. K. Sharma",
                "type": "Lecture",
            }
        ]
        self.notices: list[dict] = [
            {
                "id": "ANN_1",
                "title": "Mid-Sem Schedule Released",
                "category": "Exams",
                "created_at": datetime(2026, 12, 12, 9, 0, tzinfo=timezone.utc),
                "priority": "high",
                "description": "Exam timetable is live.",
                "author": "Exam Cell",
            }
        ]
        self.get_calls: list[str] = []
        self.raise_db_error = False

    def get_all_resources(
        self,
        subject: str | None = None,
        semester: str | int | None = None,
        unit: str | int | None = None,
        resource_type: str | None = None,
        search_text: str | None = None,
        sort: str = "recent",
    ) -> list[dict]:
        if self.raise_db_error:
            raise PyMongoError("simulated outage")

        sem_candidates = set(mongo_repository.normalize_semester_filter(semester))
        unit_candidates = set(mongo_repository.normalize_unit_filter(unit))
        items = [
            deepcopy(mongo_repository.normalize_resource_record(doc))
            for doc in self.resources
        ]
        raw_by_id = {doc["id"]: doc for doc in self.resources}

        filtered: list[dict] = []
        for idx, doc in enumerate(items):
            assert doc is not None
            raw_doc = raw_by_id[doc["id"]]
            if subject and subject != "All" and doc.get("subject") != subject:
                continue
            if sem_candidates and raw_doc.get("semester") not in sem_candidates and doc.get("semester") not in sem_candidates:
                continue
            if unit_candidates and raw_doc.get("unit") not in unit_candidates and doc.get("unit") not in unit_candidates:
                continue
            if resource_type and resource_type != "All" and doc.get("type") != resource_type:
                continue
            if search_text and search_text.strip():
                q = search_text.strip().lower()
                haystack = " ".join(
                    [
                        doc.get("title", ""),
                        doc.get("subject", ""),
                        doc.get("description", ""),
                        doc.get("subjectCode", ""),
                    ]
                ).lower()
                if q not in haystack:
                    continue
            filtered.append(doc)

        if sort == "title":
            filtered.sort(key=lambda d: d.get("title", ""))
        elif sort == "popular":
            filtered.sort(key=lambda d: d.get("accessCount", 0), reverse=True)
        else:
            filtered.sort(key=lambda d: d.get("uploadedAt", ""), reverse=True)
        return filtered

    def get_resource(self, id_or_key: str) -> dict | None:
        if self.raise_db_error:
            raise PyMongoError("simulated outage")
        self.get_calls.append(id_or_key)
        for doc in self.resources:
            if doc.get("id") == id_or_key or doc.get("cacheKey") == id_or_key:
                return deepcopy(mongo_repository.normalize_resource_record(doc))
        return None

    def add_resource(self, data: dict) -> str:
        if self.raise_db_error:
            raise PyMongoError("simulated outage")
        new_id = f"65f10000000000000000000{len(self.resources) + 1}"
        record = deepcopy(data)
        record["_id"] = new_id
        record["id"] = new_id
        self.resources.append(record)
        return new_id

    def update_resource(self, id_or_key: str, data: dict) -> bool:
        if self.raise_db_error:
            raise PyMongoError("simulated outage")
        for doc in self.resources:
            if doc.get("id") == id_or_key or doc.get("cacheKey") == id_or_key:
                doc.update(deepcopy(data))
                return True
        return False

    def delete_resource(self, id_or_key: str) -> bool:
        if self.raise_db_error:
            raise PyMongoError("simulated outage")
        for idx, doc in enumerate(self.resources):
            if doc.get("id") == id_or_key or doc.get("cacheKey") == id_or_key:
                del self.resources[idx]
                return True
        return False

    def get_timetable(self) -> list[dict]:
        if self.raise_db_error:
            raise PyMongoError("simulated outage")
        return deepcopy(self.timetable)

    def get_notices(self) -> list[dict]:
        if self.raise_db_error:
            raise PyMongoError("simulated outage")
        return deepcopy(self.notices)


class TestMilestone64Endpoints(unittest.TestCase):
    """Comprehensive tests for Stage 6.4 FastAPI routes and services."""

    def _build_test_app(self, upload_dir: Path, capacity: int = 2):
        repo = _InMemoryCampusRepository()
        cache_service = CacheService(
            repository=repo,
            default_policy="LRU",
            default_capacity=capacity,
        )
        app = create_app(
            upload_dir=upload_dir,
            base_url="http://localhost:8000",
            repository=repo,
            cache_service=cache_service,
        )
        return app, repo

    def test_app_registers_api_routes_uploads_and_health(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            app, _ = self._build_test_app(Path(tmp_dir))
            paths = app.openapi()["paths"]

            self.assertIn("/api/v1/health", paths)
            self.assertIn("/api/resources", paths)
            self.assertIn("/api/resources/{resource_id}", paths)
            self.assertIn("/api/timetable", paths)
            self.assertIn("/api/announcements", paths)
            self.assertIn("get", paths["/api/resources"])
            self.assertIn("post", paths["/api/resources"])
            self.assertIn("get", paths["/api/resources/{resource_id}"])
            self.assertIn("put", paths["/api/resources/{resource_id}"])
            self.assertIn("patch", paths["/api/resources/{resource_id}"])
            self.assertIn("delete", paths["/api/resources/{resource_id}"])
            self.assertIn("get", paths["/api/timetable"])
            self.assertIn("get", paths["/api/announcements"])

            mounts = [r for r in app.routes if getattr(r, "path", None) == "/uploads"]
            self.assertEqual(len(mounts), 1)
            self.assertIsInstance(mounts[0].app, StaticFiles)
            self.assertEqual(health_check()["status"], "ok")

    def test_list_resources_filtering_normalization_and_sorting(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            app, repo = self._build_test_app(Path(tmp_dir))
            req = SimpleNamespace(app=app)
            svc = get_resource_service(req)  # type: ignore[arg-type]

            all_res = list_resources(service=svc)
            self.assertEqual(len(all_res.resources), 2)
            # Default sort=recent puts 2026-11-18 before 2026-10-12.
            self.assertEqual(all_res.resources[0].cacheKey, "OS_PYQ25")

            # Filter by Sem 4 & Unit 1 matches numeric DB record (semester=4, unit=1).
            unit1 = list_resources(semester="Sem 4", unit="Unit 1", service=svc)
            self.assertEqual([r.cacheKey for r in unit1.resources], ["CN_UNIT1"])
            self.assertEqual(unit1.resources[0].semester, "Sem 4")
            self.assertEqual(unit1.resources[0].unit, "Unit 1")

            all_units = list_resources(unit="All Units", type="Question Paper", service=svc)
            self.assertEqual([r.cacheKey for r in all_units.resources], ["OS_PYQ25"])

            searched = list_resources(search="OSI", sort="title", service=svc)
            self.assertEqual([r.cacheKey for r in searched.resources], ["CN_UNIT1"])

            repo.raise_db_error = True
            with self.assertRaises(HTTPException) as ctx:
                list_resources(service=svc)
            self.assertEqual(ctx.exception.status_code, 503)

    def test_get_resource_by_object_id_and_cache_key_with_hit_miss_and_404(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            app, repo = self._build_test_app(Path(tmp_dir), capacity=1)
            svc = get_resource_service(SimpleNamespace(app=app))  # type: ignore[arg-type]

            # 1. Access by ObjectId -> MISS
            first = get_resource("65f100000000000000000001", service=svc)
            self.assertEqual(first.resource.cacheKey, "CN_UNIT1")
            self.assertEqual(first.cacheEvent.status, "MISS")  # type: ignore[union-attr]
            self.assertEqual(first.cacheEvent.policy, "LRU")  # type: ignore[union-attr]
            self.assertIsNone(first.cacheEvent.evictedKey)  # type: ignore[union-attr]
            self.assertGreaterEqual(first.cacheEvent.latencyMs, 0.01)  # type: ignore[union-attr]
            self.assertTrue(first.cacheEvent.timestamp)  # type: ignore[union-attr]
            self.assertEqual(len(repo.get_calls), 1)

            # 2. Access by cacheKey -> HIT (no DB get_resource call)
            second = get_resource("CN_UNIT1", service=svc)
            self.assertEqual(second.cacheEvent.status, "HIT")  # type: ignore[union-attr]
            self.assertEqual(len(repo.get_calls), 1)

            # 3. Access second resource at capacity=1 -> MISS + evicts CN_UNIT1
            third = get_resource("OS_PYQ25", service=svc)
            self.assertEqual(third.cacheEvent.status, "MISS")  # type: ignore[union-attr]
            self.assertEqual(third.cacheEvent.evictedKey, "CN_UNIT1")  # type: ignore[union-attr]

            # 4. Missing resource -> 404
            with self.assertRaises(HTTPException) as ctx:
                get_resource("NON_EXISTENT_ID", service=svc)
            self.assertEqual(ctx.exception.status_code, 404)

    def test_upload_resource_success_cache_invalidation_and_invalid_rejection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            app, repo = self._build_test_app(tmp_path, capacity=3)
            svc = get_resource_service(SimpleNamespace(app=app))  # type: ignore[arg-type]

            # Seed cache with CN_UNIT1 so we can verify upload invalidation too.
            get_resource("CN_UNIT1", service=svc)
            self.assertEqual(len(app.state.cache_service.get_stats().entries), 1)

            pdf_file = _FakeUploadFile("Dijkstra Notes.pdf", b"%PDF-1.4\nbody")
            uploaded = _run_coro_sync(
                upload_resource(
                    file=pdf_file,  # type: ignore[arg-type]
                    title="Dijkstra Shortest Path",
                    subject="Computer Networks",
                    subjectCode="CS401",
                    semester="Sem 4",
                    unit="Unit 3",
                    type="Notes",
                    author="Prof. K. Sharma",
                    description="Shortest path notes",
                    tags='["Dijkstra", "Graphs"]',
                    service=svc,
                )
            )
            self.assertIsNone(uploaded.cacheEvent)  # type: ignore[attr-defined]
            res = uploaded.resource  # type: ignore[attr-defined]
            self.assertEqual(res.title, "Dijkstra Shortest Path")
            self.assertEqual(res.subjectCode, "CS401")
            self.assertEqual(res.fileType, "PDF")
            self.assertEqual(res.tags, ["Dijkstra", "Graphs"])
            self.assertTrue(res.fileUrl.startswith("http://localhost:8000/uploads/"))
            stored_name = res.fileUrl.rsplit("/", 1)[-1]
            self.assertTrue((tmp_path / stored_name).is_file())
            self.assertEqual(len(repo.resources), 3)

            # Invalid upload (non-PDF) -> HTTP 400 and no filesystem path exposed.
            bad_file = _FakeUploadFile("malware.txt", b"not a pdf", content_type="text/plain")
            with self.assertRaises(HTTPException) as bad_ctx:
                _run_coro_sync(
                    upload_resource(
                        file=bad_file,  # type: ignore[arg-type]
                        title="Bad Upload",
                        subject="Computer Networks",
                        service=svc,
                    )
                )
            self.assertEqual(bad_ctx.exception.status_code, 400)
            self.assertNotIn(str(tmp_path), bad_ctx.exception.detail)
            self.assertEqual(len(repo.resources), 3)

    def test_timetable_and_announcements_endpoints(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            app, repo = self._build_test_app(Path(tmp_dir))
            campus_svc = get_campus_service(SimpleNamespace(app=app))  # type: ignore[arg-type]

            tt = get_timetable(service=campus_svc)
            self.assertEqual(len(tt.classes), 1)
            self.assertEqual(tt.classes[0].id, "TT_1")
            self.assertEqual(tt.classes[0].subjectCode, "CS401")
            self.assertEqual(tt.classes[0].day, "Monday")

            ann = get_announcements(service=campus_svc)
            self.assertEqual(len(ann.announcements), 1)
            self.assertEqual(ann.announcements[0].id, "ANN_1")
            self.assertEqual(ann.announcements[0].date, "2026-12-12")
            self.assertEqual(ann.announcements[0].summary, "Exam timetable is live.")

            repo.raise_db_error = True
            with self.assertRaises(HTTPException) as tt_err:
                get_timetable(service=campus_svc)
            self.assertEqual(tt_err.exception.status_code, 503)

            with self.assertRaises(HTTPException) as ann_err:
                get_announcements(service=campus_svc)
            self.assertEqual(ann_err.exception.status_code, 503)


if __name__ == "__main__":
    unittest.main()

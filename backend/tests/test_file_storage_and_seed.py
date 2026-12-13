"""Unit tests for PDF file storage, static /uploads mount, and seed data."""

from copy import deepcopy
from io import BytesIO
from pathlib import Path
import tempfile
import unittest

from starlette.responses import FileResponse
from starlette.staticfiles import StaticFiles

from app.api.routes.health import health_check
from app.core.config import BACKEND_DIR, settings
from app.main import create_app
from app.services.file_storage import (
    FileValidationError,
    build_file_url,
    format_file_size,
    generate_unique_filename,
    sanitize_filename,
    save_pdf_bytes,
    save_pdf_stream,
)
from app.services.seed_data import (
    SEED_NOTICES,
    SEED_RESOURCES,
    SEED_SUBJECTS,
    SEED_TIMETABLE,
    get_seed_summary,
    seed_database,
)


class _FakeMongoRepository:
    """In-memory mock repository verifying idempotent seed behavior."""

    def __init__(self) -> None:
        self.resources: list[dict] = []
        self.subjects: list[dict] = []
        self.notices: list[dict] = []
        self.timetable: list[dict] = []
        self.delete_called = False

    def get_all_resources(self) -> list[dict]:
        return deepcopy(self.resources)

    def add_resource(self, data: dict) -> str:
        rec = deepcopy(data)
        rec["id"] = f"res_{len(self.resources) + 1}"
        self.resources.append(rec)
        return rec["id"]

    def get_subjects(self) -> list[dict]:
        return deepcopy(self.subjects)

    def add_subject(self, data: dict) -> str:
        rec = deepcopy(data)
        rec["id"] = f"sub_{len(self.subjects) + 1}"
        self.subjects.append(rec)
        return rec["id"]

    def get_notices(self) -> list[dict]:
        return deepcopy(self.notices)

    def add_notice(self, data: dict) -> str:
        rec = deepcopy(data)
        rec["id"] = f"not_{len(self.notices) + 1}"
        self.notices.append(rec)
        return rec["id"]

    def get_timetable(self) -> list[dict]:
        return deepcopy(self.timetable)

    def add_timetable(self, data: dict) -> str:
        rec = deepcopy(data)
        rec["id"] = f"tt_{len(self.timetable) + 1}"
        self.timetable.append(rec)
        return rec["id"]

    def delete_resource(self, resource_id: str) -> bool:
        self.delete_called = True
        return False


class TestFileStorage(unittest.TestCase):
    """Tests for PDF upload validation, sanitization, sizing, and URL generation."""

    def test_filename_sanitization_and_rejection(self) -> None:
        self.assertEqual(
            sanitize_filename("../../CN Unit 1 (Final)!.PDF"),
            "CN_Unit_1_Final.pdf",
        )
        self.assertEqual(sanitize_filename("@@@.pdf"), "document.pdf")
        self.assertEqual(sanitize_filename(r"C:\fakepath\os notes.pdf"), "os_notes.pdf")

        self.assertEqual(sanitize_filename("lecture_notes.txt"), "lecture_notes.txt")
        self.assertEqual(sanitize_filename("slides.PPTX"), "slides.pptx")

        for bad_name in ("", "   ", "malware.html", "script.exe", "bundle.js", "noext", "../.."):
            with self.subTest(filename=bad_name):
                with self.assertRaises(FileValidationError):
                    sanitize_filename(bad_name)

    def test_unique_filenames_and_no_overwrite(self) -> None:
        name1 = generate_unique_filename("notes.pdf")
        name2 = generate_unique_filename("notes.pdf")
        self.assertNotEqual(name1, name2)
        self.assertTrue(name1.endswith(".pdf"))
        self.assertTrue(name2.endswith(".pdf"))

        with tempfile.TemporaryDirectory() as tmp_dir:
            payload1 = b"%PDF-1.4\nfirst"
            payload2 = b"%PDF-1.4\nsecond"
            r1 = save_pdf_bytes(
                filename="notes.pdf",
                content=payload1,
                content_type="application/pdf",
                upload_dir=Path(tmp_dir),
                base_url="http://localhost:8000",
            )
            r2 = save_pdf_bytes(
                filename="notes.pdf",
                content=payload2,
                content_type="application/pdf",
                upload_dir=Path(tmp_dir),
                base_url="http://localhost:8000",
            )
            self.assertNotEqual(r1.stored_filename, r2.stored_filename)
            self.assertEqual((Path(tmp_dir) / r1.stored_filename).read_bytes(), payload1)
            self.assertEqual((Path(tmp_dir) / r2.stored_filename).read_bytes(), payload2)

    def test_pdf_validation_rejects_invalid_content(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            with self.assertRaises(FileValidationError):
                save_pdf_bytes(
                    filename="notes.pdf",
                    content=b"%PDF-1.4\nok",
                    content_type="text/plain",
                    upload_dir=Path(tmp_dir),
                )
            with self.assertRaises(FileValidationError):
                save_pdf_bytes(
                    filename="notes.pdf",
                    content=b"",
                    content_type="application/pdf",
                    upload_dir=Path(tmp_dir),
                )
            with self.assertRaises(FileValidationError):
                save_pdf_bytes(
                    filename="notes.pdf",
                    content=b"<html>not a pdf</html>",
                    content_type="application/pdf",
                    upload_dir=Path(tmp_dir),
                )
            with self.assertRaises(FileValidationError):
                save_pdf_bytes(
                    filename="notes.pdf",
                    content=b"%PDF-1.4\n" + b"a" * 100,
                    content_type="application/pdf",
                    upload_dir=Path(tmp_dir),
                    max_bytes=50,
                )

    def test_file_size_calculation_stream_and_url_without_local_path_leak(self) -> None:
        self.assertEqual(format_file_size(512), "512 B")
        self.assertEqual(format_file_size(2048), "2.0 KB")
        self.assertEqual(format_file_size(2 * 1024 * 1024), "2.00 MB")
        with self.assertRaises(ValueError):
            format_file_size(-1)
        with self.assertRaises(ValueError):
            format_file_size(True)  # type: ignore[arg-type]

        self.assertEqual(
            build_file_url("cn_123.pdf", base_url="http://localhost:8000/"),
            "http://localhost:8000/uploads/cn_123.pdf",
        )

        with tempfile.TemporaryDirectory() as tmp_dir:
            pdf_bytes = b"%PDF-1.4\n" + b"0" * 2040
            result = save_pdf_stream(
                filename="CS401 Unit 1.pdf",
                stream=BytesIO(pdf_bytes),
                content_type="application/pdf",
                upload_dir=Path(tmp_dir),
                base_url="http://localhost:8000/",
            )
            self.assertEqual(result.file_type, "PDF")
            self.assertEqual(result.size_bytes, len(pdf_bytes))
            self.assertEqual(result.file_size, "2.0 KB")
            self.assertEqual(
                result.file_url,
                f"http://localhost:8000/uploads/{result.stored_filename}",
            )
            self.assertNotIn(str(tmp_dir), str(result))


class TestStaticUploadsAndHealth(unittest.TestCase):
    """Verify static /uploads mount and preserved /api/v1/health endpoint."""

    def test_default_upload_path_is_under_backend_uploads(self) -> None:
        self.assertEqual(settings.upload_path, BACKEND_DIR / "uploads")

    def test_app_mounts_uploads_and_preserves_health_endpoint(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            pdf_payload = b"%PDF-1.4\nhello"
            stored = save_pdf_bytes(
                filename="sample.pdf",
                content=pdf_payload,
                content_type="application/pdf",
                upload_dir=tmp_path,
            )

            app = create_app(upload_dir=tmp_path)
            mounts = [r for r in app.routes if getattr(r, "path", None) == "/uploads"]
            self.assertEqual(len(mounts), 1)
            static_app = mounts[0].app
            self.assertIsInstance(static_app, StaticFiles)
            self.assertEqual(Path(static_app.directory), tmp_path)

            openapi_paths = app.openapi()["paths"]
            self.assertIn("/api/v1/health", openapi_paths)
            self.assertIn("get", openapi_paths["/api/v1/health"])
            self.assertEqual(health_check()["status"], "ok")

            full_path, stat_result = static_app.lookup_path(stored.stored_filename)
            self.assertIsNotNone(stat_result)
            self.assertEqual(Path(full_path), tmp_path / stored.stored_filename)

            response = static_app.file_response(
                full_path,
                stat_result,  # type: ignore[arg-type]
                scope={"type": "http", "method": "GET", "headers": []},
            )
            self.assertIsInstance(response, FileResponse)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.media_type, "application/pdf")


class TestSeedDataHelper(unittest.TestCase):
    """Tests for seed counts and idempotency without touching Atlas."""

    def test_seed_counts_match_frontend_mock_data(self) -> None:
        summary = get_seed_summary()
        self.assertEqual(summary["resources"], len(SEED_RESOURCES))
        self.assertEqual(summary["subjects"], len(SEED_SUBJECTS))
        self.assertEqual(summary["timetable"], len(SEED_TIMETABLE))
        self.assertEqual(summary["announcements"], len(SEED_NOTICES))
        self.assertEqual(summary["resources"], 9)
        self.assertEqual(summary["subjects"], 7)
        self.assertEqual(summary["timetable"], 9)
        self.assertEqual(summary["announcements"], 4)
        self.assertEqual(summary["total"], 29)

    def test_seed_database_is_idempotent_and_preserves_user_records(self) -> None:
        fake_repo = _FakeMongoRepository()
        fake_repo.add_resource(
            {"cacheKey": "USER_CUSTOM_1", "title": "My Custom Notes"}
        )

        dry = seed_database(fake_repo, dry_run=True)
        self.assertTrue(dry["dry_run"])
        self.assertEqual(dry["resources"]["inserted"], 9)
        self.assertEqual(len(fake_repo.resources), 1)

        first = seed_database(fake_repo)
        self.assertEqual(first["resources"], {"total_seed": 9, "inserted": 9, "skipped": 0})
        self.assertEqual(first["subjects"], {"total_seed": 7, "inserted": 7, "skipped": 0})
        self.assertEqual(first["notices"], {"total_seed": 4, "inserted": 4, "skipped": 0})
        self.assertEqual(first["timetable"], {"total_seed": 9, "inserted": 9, "skipped": 0})
        self.assertEqual(len(fake_repo.resources), 10)  # 1 user record + 9 seeded

        second = seed_database(fake_repo)
        self.assertEqual(second["resources"], {"total_seed": 9, "inserted": 0, "skipped": 9})
        self.assertEqual(second["subjects"], {"total_seed": 7, "inserted": 0, "skipped": 7})
        self.assertEqual(second["notices"], {"total_seed": 4, "inserted": 0, "skipped": 4})
        self.assertEqual(second["timetable"], {"total_seed": 9, "inserted": 0, "skipped": 9})
        self.assertEqual(len(fake_repo.resources), 10)
        self.assertEqual(fake_repo.resources[0]["title"], "My Custom Notes")
        self.assertFalse(fake_repo.delete_called)


if __name__ == "__main__":
    unittest.main()

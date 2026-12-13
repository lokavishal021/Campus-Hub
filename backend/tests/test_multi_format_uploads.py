"""Tests for multi-format upload, replacement, deletion, and compatibility."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
import zipfile

from fastapi import HTTPException

from app.api.dependencies import get_cache_service, get_resource_service
from app.api.routes.cache import get_cache_stats
from app.api.routes.resources import (
    delete_resource,
    get_resource,
    list_resources,
    update_resource,
    upload_resource,
)
from app.main import create_app
from app.services.cache_service import CacheService
from app.services.file_storage import DEFAULT_MAX_FILE_BYTES
from tests.test_resource_campus_endpoints import (
    _FakeUploadFile,
    _InMemoryCampusRepository,
    _run_coro_sync,
)
from tests.test_resource_update_delete import (
    _build_starlette_request,
    _encode_multipart,
)


def _make_ooxml_bytes(folder: str, entry_name: str) -> bytes:
    """Create a minimal valid OOXML ZIP archive (docx/pptx/xlsx)."""
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", "<Types></Types>")
        zf.writestr(f"{folder}/{entry_name}", "<root/>")
    return buf.getvalue()


OLE2_SAMPLE = b"\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1" + b"\x00" * 32
WEBP_SAMPLE = b"RIFF\x20\x00\x00\x00WEBPVP8 \x00\x00\x00\x00"
PNG_SAMPLE = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
JPG_SAMPLE = b"\xFF\xD8\xFF\xE0\x00\x10JFIF"


class TestMultiFormatAcademicUploads(unittest.TestCase):
    """Verify multi-format upload, edit, replacement, delete, and legacy compatibility."""

    def _build_app(self, upload_dir: Path):
        repo = _InMemoryCampusRepository()
        cache_svc = CacheService(repository=repo, default_policy="LRU", default_capacity=4)
        app = create_app(
            upload_dir=upload_dir,
            base_url="http://127.0.0.1:8000",
            repository=repo,
            cache_service=cache_svc,
        )
        return app, repo

    def test_upload_all_supported_formats_and_preserve_metadata(self) -> None:
        samples = [
            ("notes.pdf", b"%PDF-1.4\nhello", "application/pdf", "PDF", ".pdf", "application/pdf"),
            ("legacy.doc", OLE2_SAMPLE, "application/msword", "DOC", ".doc", "application/msword"),
            (
                "report.docx",
                _make_ooxml_bytes("word", "document.xml"),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "DOCX",
                ".docx",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            ),
            ("deck.ppt", OLE2_SAMPLE, "application/vnd.ms-powerpoint", "PPT", ".ppt", "application/vnd.ms-powerpoint"),
            (
                "slides.pptx",
                _make_ooxml_bytes("ppt", "presentation.xml"),
                "application/vnd.openxmlformats-officedocument.presentationml.presentation",
                "PPTX",
                ".pptx",
                "application/vnd.openxmlformats-officedocument.presentationml.presentation",
            ),
            ("sheet.xls", OLE2_SAMPLE, "application/vnd.ms-excel", "XLS", ".xls", "application/vnd.ms-excel"),
            (
                "grades.xlsx",
                _make_ooxml_bytes("xl", "workbook.xml"),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                "XLSX",
                ".xlsx",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            ),
            ("diagram.jpg", JPG_SAMPLE, "image/jpeg", "JPG", ".jpg", "image/jpeg"),
            ("scan.jpeg", JPG_SAMPLE, "image/jpeg", "JPEG", ".jpeg", "image/jpeg"),
            ("chart.png", PNG_SAMPLE, "image/png", "PNG", ".png", "image/png"),
            ("figure.webp", WEBP_SAMPLE, "image/webp", "WEBP", ".webp", "image/webp"),
            ("summary.txt", b"OSI 7-layer summary\n", "text/plain", "TXT", ".txt", "text/plain"),
            ("metrics.csv", b"policy,hitRate\nLRU,78.5\n", "text/csv", "CSV", ".csv", "text/csv"),
        ]

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            app, repo = self._build_app(tmp_path)
            res_svc = get_resource_service(SimpleNamespace(app=app))  # type: ignore[arg-type]

            for idx, (fname, content, mime, exp_type, exp_ext, exp_mime) in enumerate(samples, start=1):
                with self.subTest(filename=fname):
                    resp = _run_coro_sync(
                        upload_resource(
                            file=_FakeUploadFile(fname, content, content_type=mime),  # type: ignore[arg-type]
                            title=f"Sample {exp_type} #{idx}",
                            subject="Computer Networks",
                            subjectCode="CS401",
                            semester="Sem 4",
                            unit="Unit 6",
                            type="Notes",
                            author="Student Tester",
                            description=f"Testing {exp_type}",
                            tags=f'["{exp_type}"]',
                            service=res_svc,
                        )
                    )
                    resource = resp.resource  # type: ignore[attr-defined]
                    self.assertEqual(resource.fileType, exp_type)
                    self.assertEqual(resource.fileExtension, exp_ext)
                    self.assertEqual(resource.mimeType, exp_mime)
                    self.assertEqual(resource.fileName, fname)
                    self.assertTrue(resource.fileSize)
                    self.assertTrue(resource.fileUrl.endswith(exp_ext))
                    stored_name = resource.fileUrl.rsplit("/", 1)[-1]
                    self.assertTrue((tmp_path / stored_name).is_file())
                    self.assertEqual(
                        repo.get_resource(resource.id)["mimeType"],
                        exp_mime,
                    )

    def test_rejects_invalid_extensions_mimes_signatures_and_oversized_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            app, _ = self._build_app(tmp_path)
            res_svc = get_resource_service(SimpleNamespace(app=app))  # type: ignore[arg-type]

            invalid_cases = [
                ("payload.exe", b"MZ\x90\x00", "application/octet-stream"),
                ("page.html", b"<html>hi</html>", "text/html"),
                ("archive.zip", _make_ooxml_bytes("word", "document.xml"), "application/zip"),
                ("fake.pdf", b"not-a-pdf", "application/pdf"),
                ("fake_mime.png", PNG_SAMPLE, "text/html"),
                ("wrong_ooxml.docx", _make_ooxml_bytes("xl", "workbook.xml"), "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
                ("binary.txt", b"hello\x00world", "text/plain"),
                ("bad.webp", b"RIFF\x00\x00\x00\x00AVI ", "image/webp"),
                ("empty.csv", b"", "text/csv"),
            ]

            for fname, content, mime in invalid_cases:
                with self.subTest(filename=fname, mime=mime):
                    with self.assertRaises(HTTPException) as ctx:
                        _run_coro_sync(
                            upload_resource(
                                file=_FakeUploadFile(fname, content, content_type=mime),  # type: ignore[arg-type]
                                title="Invalid",
                                subject="Computer Networks",
                                service=res_svc,
                            )
                        )
                    self.assertEqual(ctx.exception.status_code, 400)

            # Exceeding 25 MB limit
            oversized = b"%PDF-1.4\n" + b"a" * DEFAULT_MAX_FILE_BYTES
            with self.assertRaises(HTTPException) as size_ctx:
                _run_coro_sync(
                    upload_resource(
                        file=_FakeUploadFile("huge.pdf", oversized, content_type="application/pdf"),  # type: ignore[arg-type]
                        title="Oversized PDF",
                        subject="Computer Networks",
                        service=res_svc,
                    )
                )
            self.assertEqual(size_ctx.exception.status_code, 400)
            self.assertEqual(list(tmp_path.iterdir()), [])

    def test_metadata_edit_cross_format_replacement_and_delete_cleanup(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            app, _ = self._build_app(tmp_path)
            req = SimpleNamespace(app=app)
            res_svc = get_resource_service(req)  # type: ignore[arg-type]
            cache_svc = get_cache_service(req)  # type: ignore[arg-type]

            # 1. Upload initial PDF
            created = _run_coro_sync(
                upload_resource(
                    file=_FakeUploadFile("Unit1.pdf", b"%PDF-1.4\ninitial", content_type="application/pdf"),  # type: ignore[arg-type]
                    title="Initial PDF",
                    subject="Operating Systems",
                    subjectCode="CS402",
                    semester="Sem 4",
                    unit="Unit 1",
                    type="Notes",
                    author="Student",
                    description="Initial notes",
                    tags='["OS"]',
                    service=res_svc,
                )
            ).resource  # type: ignore[attr-defined]
            pdf_path = tmp_path / created.fileUrl.rsplit("/", 1)[-1]
            self.assertTrue(pdf_path.is_file())

            # Warm cache
            self.assertEqual(get_resource(created.id, service=res_svc).cacheEvent.status, "MISS")
            self.assertEqual(get_resource(created.id, service=res_svc).cacheEvent.status, "HIT")

            # 2. Metadata-only edit keeps PDF intact and invalidates cache
            meta_body, meta_ct = _encode_multipart({"title": "Initial PDF Renamed", "unit": "Unit 2"})
            meta_req = _build_starlette_request(
                "PUT",
                f"/api/resources/{created.id}",
                body=meta_body,
                content_type=meta_ct,
            )
            meta_updated = _run_coro_sync(
                update_resource(created.id, request=meta_req, service=res_svc)
            ).resource  # type: ignore[attr-defined]
            self.assertEqual(meta_updated.title, "Initial PDF Renamed")
            self.assertEqual(meta_updated.fileUrl, created.fileUrl)
            self.assertTrue(pdf_path.is_file())
            self.assertEqual(get_cache_stats(service=cache_svc).entries, [])

            # Re-warm cache, then replace PDF with DOCX
            self.assertEqual(get_resource(created.id, service=res_svc).cacheEvent.status, "MISS")
            docx_bytes = _make_ooxml_bytes("word", "document.xml")
            rep_body, rep_ct = _encode_multipart(
                {"title": "Replaced With DOCX", "unit": "Unit 6"},
                file_field=(
                    "file",
                    "OS_Unit6.docx",
                    docx_bytes,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                ),
            )
            rep_req = _build_starlette_request(
                "PATCH",
                f"/api/resources/{created.id}",
                body=rep_body,
                content_type=rep_ct,
            )
            rep_updated = _run_coro_sync(
                update_resource(created.id, request=rep_req, service=res_svc)
            ).resource  # type: ignore[attr-defined]
            docx_path = tmp_path / rep_updated.fileUrl.rsplit("/", 1)[-1]
            self.assertFalse(pdf_path.is_file())
            self.assertTrue(docx_path.is_file())
            self.assertEqual(rep_updated.fileType, "DOCX")
            self.assertEqual(rep_updated.fileExtension, ".docx")
            self.assertEqual(get_cache_stats(service=cache_svc).entries, [])

            # 3. Replace DOCX with PNG, then delete and verify file cleanup
            png_body, png_ct = _encode_multipart(
                {"title": "Replaced With PNG"},
                file_field=("file", "Diagram.png", PNG_SAMPLE, "image/png"),
            )
            png_req = _build_starlette_request(
                "PUT",
                f"/api/resources/{created.id}",
                body=png_body,
                content_type=png_ct,
            )
            png_updated = _run_coro_sync(
                update_resource(created.id, request=png_req, service=res_svc)
            ).resource  # type: ignore[attr-defined]
            png_path = tmp_path / png_updated.fileUrl.rsplit("/", 1)[-1]
            self.assertFalse(docx_path.is_file())
            self.assertTrue(png_path.is_file())
            self.assertEqual(png_updated.fileType, "PNG")
            self.assertEqual(png_updated.fileExtension, ".png")

            del_resp = delete_resource(created.id, service=res_svc)
            self.assertTrue(del_resp.deleted)
            self.assertFalse(png_path.is_file())
            with self.assertRaises(HTTPException) as ctx:
                get_resource(created.id, service=res_svc)
            self.assertEqual(ctx.exception.status_code, 404)

    def test_legacy_records_without_extension_or_mime_remain_compatible(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            app, _ = self._build_app(Path(tmp_dir))
            res_svc = get_resource_service(SimpleNamespace(app=app))  # type: ignore[arg-type]

            listed = list_resources(service=res_svc).resources
            legacy_cn = next(r for r in listed if r.cacheKey == "CN_UNIT1")
            self.assertEqual(legacy_cn.fileType, "PDF")
            self.assertEqual(legacy_cn.fileExtension, ".pdf")
            self.assertIsNone(legacy_cn.mimeType)


if __name__ == "__main__":
    unittest.main()

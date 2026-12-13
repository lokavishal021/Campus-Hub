"""Tests for student resource metadata editing, PDF replacement, deletion, and cache invalidation."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from fastapi import HTTPException
from starlette.requests import Request

from app.api.dependencies import get_cache_service, get_resource_service
from app.api.routes.cache import get_cache_stats, update_cache_policy
from app.api.routes.resources import (
    delete_resource,
    get_resource,
    list_resources,
    update_resource,
    upload_resource,
)
from app.main import create_app
from app.schemas.cache import CachePolicyUpdate
from app.services.cache_service import CacheService
from app.services.file_storage import delete_uploaded_pdf, resolve_uploaded_pdf_path
from tests.test_resource_campus_endpoints import (
    _FakeUploadFile,
    _InMemoryCampusRepository,
    _run_coro_sync,
)


def _encode_multipart(
    fields: dict[str, str],
    *,
    file_field: tuple[str, str, bytes, str] | None = None,
    boundary: str = "----CampusHubTestBoundary",
) -> tuple[bytes, str]:
    """Encode a multipart/form-data body without external HTTP dependencies."""
    parts: list[bytes] = []
    for name, value in fields.items():
        parts.append(f"--{boundary}\r\n".encode("utf-8"))
        parts.append(
            f'Content-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode(
                "utf-8"
            )
        )
    if file_field is not None:
        field_name, filename, content, content_type = file_field
        parts.append(f"--{boundary}\r\n".encode("utf-8"))
        parts.append(
            (
                f'Content-Disposition: form-data; name="{field_name}"; '
                f'filename="{filename}"\r\n'
                f"Content-Type: {content_type}\r\n\r\n"
            ).encode("utf-8")
        )
        parts.append(content + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode("utf-8"))
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def _build_starlette_request(
    method: str,
    path: str,
    *,
    body: bytes = b"",
    content_type: str | None = None,
) -> Request:
    """Build an in-memory Starlette Request without starting an asyncio event loop."""
    headers: list[tuple[bytes, bytes]] = [(b"host", b"testserver")]
    if content_type:
        headers.append((b"content-type", content_type.encode("latin-1")))
    if body:
        headers.append((b"content-length", str(len(body)).encode("latin-1")))

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method.upper(),
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("ascii"),
        "query_string": b"",
        "headers": headers,
        "client": ("127.0.0.1", 12345),
        "server": ("testserver", 80),
    }

    sent_body = False

    async def receive() -> dict[str, object]:
        nonlocal sent_body
        if not sent_body:
            sent_body = True
            return {"type": "http.request", "body": body, "more_body": False}
        return {"type": "http.disconnect"}

    return Request(scope, receive)


class TestResourceUpdateAndDelete(unittest.TestCase):
    """Verify student upload, metadata update, PDF replacement, delete, and cache invalidation."""

    def _build_app(self, upload_dir: Path, *, policy: str = "LRU", capacity: int = 3):
        repo = _InMemoryCampusRepository()
        cache_svc = CacheService(
            repository=repo,
            default_policy=policy,
            default_capacity=capacity,
        )
        app = create_app(
            upload_dir=upload_dir,
            base_url="http://127.0.0.1:8000",
            repository=repo,
            cache_service=cache_svc,
        )
        return app, repo

    def test_safe_pdf_delete_rejects_arbitrary_and_shared_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            keep_file = tmp_path / ".gitkeep"
            keep_file.write_text("", encoding="utf-8")
            outside_file = tmp_path.parent / "outside_secret.pdf"
            outside_file.write_bytes(b"%PDF-1.4\nsecret")
            try:
                self.assertIsNone(
                    resolve_uploaded_pdf_path(
                        "http://127.0.0.1:8000/uploads/../outside_secret.pdf",
                        upload_dir=tmp_path,
                    )
                )
                self.assertIsNone(
                    resolve_uploaded_pdf_path(
                        "http://127.0.0.1:8000/uploads/.gitkeep",
                        upload_dir=tmp_path,
                    )
                )
                self.assertIsNone(
                    resolve_uploaded_pdf_path(
                        "https://example.com/files/notes.pdf",
                        upload_dir=tmp_path,
                    )
                )
                self.assertFalse(
                    delete_uploaded_pdf(
                        "http://127.0.0.1:8000/uploads/../outside_secret.pdf",
                        upload_dir=tmp_path,
                    )
                )
                self.assertTrue(outside_file.is_file())
                self.assertTrue(keep_file.is_file())
            finally:
                outside_file.unlink(missing_ok=True)

    def test_metadata_only_update_persists_and_invalidates_cache(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            app, _ = self._build_app(Path(tmp_dir))
            req = SimpleNamespace(app=app)
            res_svc = get_resource_service(req)  # type: ignore[arg-type]
            cache_svc = get_cache_service(req)  # type: ignore[arg-type]

            # Warm cache with CN_UNIT1 (HIT on second access).
            self.assertEqual(get_resource("CN_UNIT1", service=res_svc).cacheEvent.status, "MISS")
            self.assertEqual(get_resource("CN_UNIT1", service=res_svc).cacheEvent.status, "HIT")
            self.assertEqual(len(get_cache_stats(service=cache_svc).entries), 1)

            # Metadata-only PUT via multipart/form-data (Unit 6 + updated fields).
            body, content_type = _encode_multipart(
                {
                    "title": "Computer Networks — Unit 6: Application Layer",
                    "subject": "Computer Networks",
                    "subjectCode": "CS401",
                    "semester": "Sem 4",
                    "unit": "Unit 6",
                    "type": "Notes",
                    "author": "Prof. K. Sharma",
                    "description": "DNS, HTTP/3, SMTP, and TLS",
                    "tags": '["DNS", "HTTP3", "Unit 6"]',
                }
            )
            put_req = _build_starlette_request(
                "PUT",
                "/api/resources/65f100000000000000000001",
                body=body,
                content_type=content_type,
            )
            updated_resp = _run_coro_sync(
                update_resource(
                    "65f100000000000000000001",
                    request=put_req,
                    service=res_svc,
                )
            )
            updated = updated_resp.resource  # type: ignore[attr-defined]
            self.assertEqual(updated.title, "Computer Networks — Unit 6: Application Layer")
            self.assertEqual(updated.unit, "Unit 6")
            self.assertEqual(updated.tags, ["DNS", "HTTP3", "Unit 6"])
            self.assertEqual(updated.fileUrl, "http://localhost:8000/uploads/cn_u1.pdf")

            # Cache entry must be invalidated so next access is a MISS returning updated data.
            self.assertEqual(get_cache_stats(service=cache_svc).entries, [])
            refetched = get_resource("CN_UNIT1", service=res_svc)
            self.assertEqual(refetched.cacheEvent.status, "MISS")  # type: ignore[union-attr]
            self.assertEqual(refetched.resource.unit, "Unit 6")

            # Metadata-only PATCH via application/json also works and invalidates cache.
            patch_body = json.dumps(
                {"title": "CN Unit 6 Revised", "author": "Student Editor"}
            ).encode("utf-8")
            patch_req = _build_starlette_request(
                "PATCH",
                "/api/resources/CN_UNIT1",
                body=patch_body,
                content_type="application/json",
            )
            patch_resp = _run_coro_sync(
                update_resource("CN_UNIT1", request=patch_req, service=res_svc)
            )
            self.assertEqual(patch_resp.resource.title, "CN Unit 6 Revised")  # type: ignore[attr-defined]
            self.assertEqual(patch_resp.resource.author, "Student Editor")  # type: ignore[attr-defined]
            self.assertEqual(get_cache_stats(service=cache_svc).entries, [])

    def test_pdf_replacement_invalid_pdf_and_shared_file_safety(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            app, repo = self._build_app(tmp_path)
            res_svc = get_resource_service(SimpleNamespace(app=app))  # type: ignore[arg-type]

            uploaded = _run_coro_sync(
                upload_resource(
                    file=_FakeUploadFile("Original_AI.pdf", b"%PDF-1.4\noriginal"),  # type: ignore[arg-type]
                    title="AI Unit 1",
                    subject="Artificial Intelligence",
                    subjectCode="CS502",
                    semester="Sem 5",
                    unit="Unit 1",
                    type="Notes",
                    author="Student Contributor",
                    description="Original AI notes",
                    tags='["AI"]',
                    service=res_svc,
                )
            )
            created_res = uploaded.resource  # type: ignore[attr-defined]
            old_filename = created_res.fileUrl.rsplit("/", 1)[-1]
            old_path = tmp_path / old_filename
            self.assertTrue(old_path.is_file())

            # Invalid replacement file -> HTTP 400; original file and metadata remain intact.
            bad_body, bad_ct = _encode_multipart(
                {"title": "Should Not Apply", "unit": "Unit 6"},
                file_field=("file", "malicious.exe", b"not-a-pdf", "application/octet-stream"),
            )
            bad_req = _build_starlette_request(
                "PUT",
                f"/api/resources/{created_res.id}",
                body=bad_body,
                content_type=bad_ct,
            )
            with self.assertRaises(HTTPException) as bad_ctx:
                _run_coro_sync(
                    update_resource(created_res.id, request=bad_req, service=res_svc)
                )
            self.assertEqual(bad_ctx.exception.status_code, 400)
            self.assertTrue(old_path.is_file())
            self.assertEqual(repo.get_resource(created_res.id)["title"], "AI Unit 1")

            # Valid PDF replacement -> new file saved, old file deleted, metadata updated.
            good_body, good_ct = _encode_multipart(
                {"title": "AI Unit 6 Corrected", "unit": "Unit 6"},
                file_field=(
                    "file",
                    "Corrected_AI_Unit6.pdf",
                    b"%PDF-1.4\nupdated-pdf",
                    "application/pdf",
                ),
            )
            good_req = _build_starlette_request(
                "PUT",
                f"/api/resources/{created_res.id}",
                body=good_body,
                content_type=good_ct,
            )
            good_resp = _run_coro_sync(
                update_resource(created_res.id, request=good_req, service=res_svc)
            )
            new_res = good_resp.resource  # type: ignore[attr-defined]
            new_filename = new_res.fileUrl.rsplit("/", 1)[-1]
            self.assertNotEqual(new_filename, old_filename)
            self.assertFalse(old_path.is_file())
            self.assertTrue((tmp_path / new_filename).is_file())
            self.assertEqual(new_res.unit, "Unit 6")
            self.assertEqual(new_res.fileName, "Corrected_AI_Unit6.pdf")

            # Shared file safeguard: if another record references the same fileUrl, deleting one keeps the file.
            repo.add_resource(
                {
                    "cacheKey": "SHARED_COPY",
                    "title": "Shared PDF Reference",
                    "subject": "Artificial Intelligence",
                    "fileUrl": new_res.fileUrl,
                }
            )
            del_resp = delete_resource(created_res.id, service=res_svc)
            self.assertTrue(del_resp.deleted)
            self.assertTrue((tmp_path / new_filename).is_file())

    def test_delete_resource_removes_pdf_invalidates_cache_and_blocks_retrieval(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            app, _ = self._build_app(tmp_path)
            req = SimpleNamespace(app=app)
            res_svc = get_resource_service(req)  # type: ignore[arg-type]
            cache_svc = get_cache_service(req)  # type: ignore[arg-type]

            uploaded = _run_coro_sync(
                upload_resource(
                    file=_FakeUploadFile("Temp_Unit4.pdf", b"%PDF-1.4\ntemp-content"),  # type: ignore[arg-type]
                    title="Temporary Resource",
                    subject="Computer Networks",
                    subjectCode="CS401",
                    semester="Sem 4",
                    unit="Unit 4",
                    type="Notes",
                    author="Student Contributor",
                    description="Temporary PDF",
                    tags='["Temp"]',
                    service=res_svc,
                )
            )
            created_res = uploaded.resource  # type: ignore[attr-defined]
            stored_path = tmp_path / created_res.fileUrl.rsplit("/", 1)[-1]
            self.assertTrue(stored_path.is_file())

            # Access through cache so both ID alias and cache entry exist across FIFO/LRU/LFU.
            for policy in ("FIFO", "LRU", "LFU"):
                update_cache_policy(CachePolicyUpdate(policy=policy, capacity=3), service=cache_svc)
                hit_or_miss = get_resource(created_res.id, service=res_svc)
                self.assertEqual(hit_or_miss.cacheEvent.status, "MISS")  # type: ignore[union-attr]
                self.assertEqual(len(get_cache_stats(service=cache_svc).entries), 1)

            del_resp = delete_resource(created_res.cacheKey, service=res_svc)
            self.assertTrue(del_resp.deleted)
            self.assertEqual(del_resp.id, created_res.id)
            self.assertFalse(stored_path.is_file())
            self.assertEqual(get_cache_stats(service=cache_svc).entries, [])

            # Deleted resource cannot be retrieved by ID or cacheKey and is absent from listing.
            listed_ids = [r.id for r in list_resources(service=res_svc).resources]
            self.assertNotIn(created_res.id, listed_ids)

            with self.assertRaises(HTTPException) as get_id_ctx:
                get_resource(created_res.id, service=res_svc)
            self.assertEqual(get_id_ctx.exception.status_code, 404)

            with self.assertRaises(HTTPException) as get_key_ctx:
                get_resource(created_res.cacheKey, service=res_svc)
            self.assertEqual(get_key_ctx.exception.status_code, 404)

    def test_update_and_delete_missing_resource_return_404(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            app, _ = self._build_app(Path(tmp_dir))
            res_svc = get_resource_service(SimpleNamespace(app=app))  # type: ignore[arg-type]

            put_body, put_ct = _encode_multipart({"title": "Missing"})
            put_req = _build_starlette_request(
                "PUT",
                "/api/resources/NON_EXISTENT_ID",
                body=put_body,
                content_type=put_ct,
            )
            with self.assertRaises(HTTPException) as put_ctx:
                _run_coro_sync(
                    update_resource("NON_EXISTENT_ID", request=put_req, service=res_svc)
                )
            self.assertEqual(put_ctx.exception.status_code, 404)

            patch_req = _build_starlette_request(
                "PATCH",
                "/api/resources/NON_EXISTENT_ID",
                body=b'{"title":"Missing"}',
                content_type="application/json",
            )
            with self.assertRaises(HTTPException) as patch_ctx:
                _run_coro_sync(
                    update_resource("NON_EXISTENT_ID", request=patch_req, service=res_svc)
                )
            self.assertEqual(patch_ctx.exception.status_code, 404)

            with self.assertRaises(HTTPException) as del_ctx:
                delete_resource("NON_EXISTENT_ID", service=res_svc)
            self.assertEqual(del_ctx.exception.status_code, 404)


if __name__ == "__main__":
    unittest.main()

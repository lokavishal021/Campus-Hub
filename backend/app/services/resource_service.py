"""Business logic for listing, accessing, and uploading academic resources."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import re
from typing import Any, Optional
from uuid import uuid4

from app.interfaces import mongo_repository
from app.schemas.resource import (
    Resource,
    ResourceCreate,
    ResourceListResponse,
    ResourceResponse,
)
from app.services.cache_service import CacheService
from app.services.file_storage import save_pdf_bytes

_SLUG_RE = re.compile(r"[^A-Z0-9]+")


def _coerce_resource_dict(raw: dict[str, Any]) -> dict[str, Any]:
    """Ensure optional resource fields have safe non-None defaults for Pydantic."""
    doc = dict(raw)
    doc_id = str(doc.get("id") or doc.get("_id") or "")
    doc["id"] = doc_id
    doc["cacheKey"] = str(doc.get("cacheKey") or doc_id)
    doc["title"] = str(doc.get("title") or "")
    doc["subject"] = str(doc.get("subject") or "")

    for str_field, default_val in (
        ("subjectCode", ""),
        ("semester", ""),
        ("unit", ""),
        ("type", ""),
        ("fileType", "PDF"),
        ("fileSize", ""),
        ("author", ""),
        ("accent", "indigo"),
        ("description", ""),
        ("fileUrl", ""),
    ):
        if doc.get(str_field) is None:
            doc[str_field] = default_val
        else:
            doc[str_field] = str(doc[str_field])

    uploaded_at = doc.get("uploadedAt")
    if isinstance(uploaded_at, datetime):
        doc["uploadedAt"] = uploaded_at.strftime("%Y-%m-%d")
    elif uploaded_at is None:
        doc["uploadedAt"] = ""
    else:
        doc["uploadedAt"] = str(uploaded_at)

    for int_field in ("pages", "accessCount"):
        val = doc.get(int_field)
        doc[int_field] = int(val) if isinstance(val, (int, float)) and not isinstance(val, bool) else 0

    for list_field in ("tags", "previewHighlights"):
        val = doc.get(list_field)
        if isinstance(val, list):
            doc[list_field] = [str(item) for item in val]
        else:
            doc[list_field] = []

    return doc


def _generate_cache_key(subject_code: str, title: str) -> str:
    """Build a readable cacheKey matching the frontend naming convention."""
    code = _SLUG_RE.sub("", (subject_code or "CS400").upper()) or "CS400"
    slug = _SLUG_RE.sub("_", (title or "DOC").upper()).strip("_")[:10].strip("_") or "DOC"
    return f"{code}_{slug}"


class ResourceService:
    """Service coordinating MongoDB resource queries, uploads, and CacheService."""

    def __init__(
        self,
        *,
        cache_service: CacheService,
        repository: Any = mongo_repository,
        upload_dir: Path | None = None,
        base_url: str | None = None,
    ) -> None:
        self._cache_service = cache_service
        self._repository = repository
        self._upload_dir = upload_dir
        self._base_url = base_url

    def list_resources(
        self,
        *,
        subject: Optional[str] = None,
        semester: Optional[str] = None,
        unit: Optional[str] = None,
        resource_type: Optional[str] = None,
        search: Optional[str] = None,
        sort: str = "recent",
    ) -> ResourceListResponse:
        """Fetch filtered and sorted resources from MongoDB."""
        raw_docs = self._repository.get_all_resources(
            subject=subject,
            semester=semester,
            unit=unit,
            resource_type=resource_type,
            search_text=search,
            sort=sort,
        )
        resources = [Resource(**_coerce_resource_dict(doc)) for doc in raw_docs]
        return ResourceListResponse(resources=resources)

    def get_resource(self, resource_id: str) -> Optional[ResourceResponse]:
        """Access a single resource through ``CacheService``."""
        return self._cache_service.access_resource(resource_id)

    def create_resource_upload(
        self,
        *,
        filename: str,
        content: bytes,
        content_type: str | None,
        metadata: ResourceCreate,
    ) -> ResourceResponse:
        """Validate and store an uploaded PDF, then persist metadata in MongoDB."""
        stored = save_pdf_bytes(
            filename=filename,
            content=content,
            content_type=content_type,
            upload_dir=self._upload_dir,
            base_url=self._base_url,
        )

        candidate_key = _generate_cache_key(metadata.subjectCode, metadata.title)
        if self._repository.get_resource(candidate_key) is not None:
            candidate_key = f"{candidate_key}_{uuid4().hex[:4].upper()}"

        now_utc = datetime.now(timezone.utc)
        tags = metadata.tags or [
            t for t in (metadata.subjectCode, metadata.unit, metadata.type) if t
        ]

        doc_to_insert: dict[str, Any] = {
            "cacheKey": candidate_key,
            "title": metadata.title,
            "subject": metadata.subject,
            "subjectCode": metadata.subjectCode,
            "semester": metadata.semester,
            "unit": metadata.unit,
            "type": metadata.type,
            "fileType": stored.file_type,
            "fileName": stored.original_filename,
            "fileSize": stored.file_size,
            "pages": 0,
            "author": metadata.author or "Student Contributor",
            "uploadedAt": now_utc.strftime("%Y-%m-%d"),
            "created_at": now_utc,
            "accessCount": 0,
            "tags": tags,
            "accent": "indigo",
            "description": metadata.description,
            "fileUrl": stored.file_url,
            "previewHighlights": [
                f"Uploaded file: {stored.original_filename} ({stored.file_size})",
                f"Assigned cache key: {candidate_key}",
                f"Indexed under {metadata.subject} ({metadata.semester} · {metadata.unit})",
            ],
        }

        inserted_id = self._repository.add_resource(doc_to_insert)
        self._cache_service.invalidate_resource(candidate_key)
        self._cache_service.invalidate_resource(inserted_id)

        stored_doc = self._repository.get_resource(inserted_id)
        if stored_doc is None:
            stored_doc = {**doc_to_insert, "id": inserted_id, "_id": inserted_id}

        return ResourceResponse(
            resource=Resource(**_coerce_resource_dict(stored_doc)),
            cacheEvent=None,
        )

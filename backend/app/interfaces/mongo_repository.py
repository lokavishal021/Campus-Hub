"""Adapter around the teammate's MongoDB repository (``repository (2).py``).

Loads ``backend/.env`` before dynamically importing ``repository (2).py`` via
``importlib.util`` so the original file stays untouched and its shared
``MongoClient`` is reused without creating a duplicate client.
"""

from __future__ import annotations

from datetime import datetime
import importlib.util
from pathlib import Path
import re
from threading import RLock
from typing import Any, Optional

from pymongo import ASCENDING, DESCENDING
from pymongo.errors import PyMongoError

from app.core.config import BACKEND_DIR, load_backend_env

DEFAULT_REPOSITORY_PATH = BACKEND_DIR / "repository (2).py"

_REPO_LOCK = RLock()
_REPO_MODULE: Any | None = None

_SEMESTER_RE = re.compile(r"^(?:sem(?:ester)?\s*)?(\d+)$", re.IGNORECASE)
_UNIT_RE = re.compile(r"^(?:unit\s*)?(\d+)$", re.IGNORECASE)


def _dedupe_preserving_order(items: list[str | int]) -> tuple[str | int, ...]:
    """Return unique values in order while keeping int/str distinctions intact."""
    seen: list[str | int] = []
    for item in items:
        if not any(type(existing) is type(item) and existing == item for existing in seen):
            seen.append(item)
    return tuple(seen)


def _normalize_labeled_number_filter(
    value: str | int | None,
    *,
    label: str,
    pattern: re.Pattern[str],
) -> tuple[str | int, ...]:
    """Build filter candidates matching both labeled strings and numeric values."""
    if value is None or isinstance(value, bool):
        return ()
    if isinstance(value, int):
        return (f"{label} {value}", value)
    if not isinstance(value, str):
        return ()

    cleaned = value.strip()
    if not cleaned or cleaned.lower() == "all":
        return ()

    match = pattern.fullmatch(cleaned)
    if match:
        num = int(match.group(1))
        return _dedupe_preserving_order([cleaned, f"{label} {num}", num])
    return (cleaned,)


def normalize_semester_filter(semester: str | int | None) -> tuple[str | int, ...]:
    """Normalize semester filters (e.g., ``'Sem 4'`` <-> ``4``)."""
    return _normalize_labeled_number_filter(
        semester, label="Sem", pattern=_SEMESTER_RE
    )


def normalize_unit_filter(unit: str | int | None) -> tuple[str | int, ...]:
    """Normalize unit filters (e.g., ``'Unit 1'`` <-> ``1``, keeping ``'All Units'``)."""
    return _normalize_labeled_number_filter(unit, label="Unit", pattern=_UNIT_RE)


def _format_labeled_value(value: Any, *, label: str) -> str:
    """Format numeric semester/unit values into frontend-friendly labels."""
    if value is None or isinstance(value, bool):
        return ""
    if isinstance(value, int):
        return f"{label} {value}"
    text = str(value).strip()
    if text.isdigit():
        return f"{label} {int(text)}"
    return text


def normalize_resource_record(document: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    """Ensure a normalized resource dict preserves DB fields and frontend aliases."""
    if document is None:
        return None

    resource = dict(document)
    if "semester" in resource:
        resource["semester"] = _format_labeled_value(resource["semester"], label="Sem")
    if "unit" in resource:
        resource["unit"] = _format_labeled_value(resource["unit"], label="Unit")

    uploaded_at = resource.get("uploadedAt")
    if isinstance(uploaded_at, datetime):
        resource["uploadedAt"] = uploaded_at.isoformat()

    created_at = resource.get("created_at")
    if isinstance(created_at, datetime):
        resource["created_at"] = created_at.isoformat()

    if resource.get("id") and not resource.get("cacheKey"):
        resource["cacheKey"] = resource["id"]

    return resource


def get_repository_module(
    repo_path: Path | None = None,
    *,
    env_path: Path | None = None,
) -> Any:
    """Load ``backend/.env`` first and import ``repository (2).py`` once."""
    global _REPO_MODULE
    with _REPO_LOCK:
        if _REPO_MODULE is not None and repo_path is None:
            return _REPO_MODULE

        load_backend_env(env_path=env_path)
        target = DEFAULT_REPOSITORY_PATH if repo_path is None else Path(repo_path)
        if not target.is_file():
            raise FileNotFoundError(f"MongoDB repository file not found: {target}")

        spec = importlib.util.spec_from_file_location("teammate_repository", target)
        if spec is None or spec.loader is None:
            raise ImportError(f"Unable to load import spec for: {target}")

        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        if repo_path is None:
            _REPO_MODULE = module
        return module


def check_connection() -> bool:
    """Return True if the shared MongoDB client responds to ping, else False."""
    try:
        repo = get_repository_module()
        return bool(repo.check_connection())
    except (PyMongoError, OSError, ImportError, RuntimeError):
        return False


def close_connection() -> None:
    """Close the shared MongoDB client if the repository module was loaded."""
    global _REPO_MODULE
    with _REPO_LOCK:
        if _REPO_MODULE is None:
            return
        try:
            _REPO_MODULE.close_connection()
        finally:
            _REPO_MODULE = None


def get_resource(id_or_key: str) -> Optional[dict[str, Any]]:
    """Fetch one resource by MongoDB ``ObjectId`` or ``cacheKey``."""
    if not isinstance(id_or_key, str) or not id_or_key.strip():
        return None

    lookup = id_or_key.strip()
    repo = get_repository_module()

    document = repo.get_resource(lookup)
    if document is None:
        raw_doc = repo.resources_collection.find_one({"cacheKey": lookup})
        document = repo._normalize_resource(raw_doc) if raw_doc is not None else None

    return normalize_resource_record(document)


def get_all_resources(
    subject: Optional[str] = None,
    semester: str | int | None = None,
    unit: str | int | None = None,
    resource_type: Optional[str] = None,
    search_text: Optional[str] = None,
    sort: str = "recent",
) -> list[dict[str, Any]]:
    """List resources with normalized semester/unit and frontend filters."""
    repo = get_repository_module()
    cleaned_subject = (
        None if not subject or subject.strip().lower() == "all" else subject.strip()
    )
    cleaned_type = (
        None
        if not resource_type or resource_type.strip().lower() == "all"
        else resource_type.strip()
    )
    semester_candidates = normalize_semester_filter(semester)
    unit_candidates = normalize_unit_filter(unit)

    if not semester_candidates and not unit_candidates:
        raw_list = repo.get_all_resources(
            subject=cleaned_subject,
            semester=None,
            unit=None,
            resource_type=cleaned_type,
            search_text=search_text,
            sort=sort,
        )
        return [
            item
            for doc in raw_list
            if (item := normalize_resource_record(doc)) is not None
        ]

    query: dict[str, Any] = {}
    if cleaned_subject:
        query["$or"] = [
            {"subject": cleaned_subject},
            {"subject_id": cleaned_subject},
            {"subjectCode": cleaned_subject},
            {"subject_code": cleaned_subject},
        ]

    if semester_candidates:
        query["semester"] = {"$in": list(semester_candidates)}

    if unit_candidates:
        query["unit"] = {"$in": list(unit_candidates)}

    if cleaned_type:
        query["$and"] = query.get("$and", []) + [
            {
                "$or": [
                    {"type": cleaned_type},
                    {"resource_type": cleaned_type},
                    {"category": cleaned_type},
                ]
            }
        ]

    if search_text and search_text.strip():
        pattern = re.escape(search_text.strip())
        search_filter = {
            "$or": [
                {"title": {"$regex": pattern, "$options": "i"}},
                {"description": {"$regex": pattern, "$options": "i"}},
                {"subject": {"$regex": pattern, "$options": "i"}},
                {"subjectCode": {"$regex": pattern, "$options": "i"}},
                {"subject_code": {"$regex": pattern, "$options": "i"}},
            ]
        }
        query["$and"] = query.get("$and", []) + [search_filter]

    sort_options = {
        "recent": [("uploadedAt", DESCENDING), ("created_at", DESCENDING)],
        "popular": [("accessCount", DESCENDING), ("access_count", DESCENDING)],
        "title": [("title", ASCENDING)],
    }
    sort_fields = sort_options.get(sort.lower(), sort_options["recent"])

    cursor = repo.resources_collection.find(query).sort(sort_fields)
    results: list[dict[str, Any]] = []
    for raw_doc in cursor:
        normalized = repo._normalize_resource(raw_doc)
        final_doc = normalize_resource_record(normalized)
        if final_doc is not None:
            results.append(final_doc)
    return results


def search_resources(
    search_text: Optional[str] = None,
    subject_id: Optional[str] = None,
    category: Optional[str] = None,
    resource_type: Optional[str] = None,
    semester: str | int | None = None,
    unit: str | int | None = None,
    sort: str = "recent",
) -> list[dict[str, Any]]:
    """Search resources using the normalized filter pipeline."""
    return get_all_resources(
        subject=subject_id,
        semester=semester,
        unit=unit,
        resource_type=resource_type or category,
        search_text=search_text,
        sort=sort,
    )


def add_resource(data: dict[str, Any]) -> str:
    """Insert a resource record via the repository and return its ID."""
    repo = get_repository_module()
    return str(repo.add_resource(data))


def update_resource(id_or_key: str, data: dict[str, Any]) -> bool:
    """Update a resource by MongoDB ``ObjectId`` or ``cacheKey``."""
    repo = get_repository_module()
    if repo.update_resource(id_or_key, data):
        return True

    existing = get_resource(id_or_key)
    if existing and existing.get("id") and existing["id"] != id_or_key:
        return bool(repo.update_resource(existing["id"], data))
    return False


def delete_resource(id_or_key: str) -> bool:
    """Delete a resource by MongoDB ``ObjectId`` or ``cacheKey``."""
    repo = get_repository_module()
    if repo.delete_resource(id_or_key):
        return True

    existing = get_resource(id_or_key)
    if existing and existing.get("id") and existing["id"] != id_or_key:
        return bool(repo.delete_resource(existing["id"]))
    return False


def get_subjects() -> list[dict[str, Any]]:
    """Return all subjects from MongoDB."""
    repo = get_repository_module()
    return [doc for doc in repo.get_subjects() if doc is not None]


def add_subject(data: dict[str, Any]) -> str:
    """Insert a subject record and return its ID."""
    repo = get_repository_module()
    return str(repo.add_subject(data))


def get_notices() -> list[dict[str, Any]]:
    """Return all notices/announcements from MongoDB."""
    repo = get_repository_module()
    return [doc for doc in repo.get_notices() if doc is not None]


def add_notice(data: dict[str, Any]) -> str:
    """Insert a notice/announcement record and return its ID."""
    repo = get_repository_module()
    return str(repo.add_notice(data))


def get_timetable() -> list[dict[str, Any]]:
    """Return all timetable entries from MongoDB."""
    repo = get_repository_module()
    return [doc for doc in repo.get_timetable() if doc is not None]


def add_timetable(data: dict[str, Any]) -> str:
    """Insert a timetable entry and return its ID."""
    repo = get_repository_module()
    return str(repo.add_timetable(data))

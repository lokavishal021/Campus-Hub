"""
MongoDB repository for Smart Campus Hub.

This module handles database access only. Cache algorithms (FIFO/LRU/LFU),
PDF file storage, FastAPI routes, and request validation belong in other layers.

Environment variables:
    MONGODB_URI       MongoDB connection string
    MONGODB_DATABASE  Database name (default: resource_management)

Install dependency:
    pip install pymongo
"""

import os
import re
from datetime import datetime, timezone
from typing import Any, Optional

from bson import ObjectId
from bson.errors import InvalidId
from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.collection import Collection
from pymongo.errors import PyMongoError


MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017/")
DATABASE_NAME = os.getenv("MONGODB_DATABASE", "resource_management")

# A short timeout prevents the application from hanging for a long time
# when MongoDB is unavailable. CRUD errors are allowed to reach the service
# layer so FastAPI can return an appropriate error response.
client = MongoClient(
    MONGODB_URI,
    serverSelectionTimeoutMS=5000,
    connectTimeoutMS=5000,
)
db = client[DATABASE_NAME]

resources_collection: Collection = db["resources"]
subjects_collection: Collection = db["subjects"]
notices_collection: Collection = db["notices"]
timetables_collection: Collection = db["timetables"]


def check_connection() -> bool:
    """Return True when MongoDB responds to a ping."""
    try:
        client.admin.command("ping")
        return True
    except PyMongoError:
        return False


def _serialize_value(value: Any) -> Any:
    """Convert MongoDB ObjectIds recursively while preserving datetimes."""
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, list):
        return [_serialize_value(item) for item in value]
    if isinstance(value, tuple):
        return [_serialize_value(item) for item in value]
    if isinstance(value, dict):
        return {key: _serialize_value(item) for key, item in value.items()}
    return value


def serialize_document(document: Optional[dict]) -> Optional[dict]:
    """Return a safe copy of a MongoDB document with a string _id."""
    if document is None:
        return None

    result = _serialize_value(dict(document))
    if "_id" in result:
        result["id"] = result["_id"]
    return result


def _object_id(record_id: str) -> ObjectId:
    """Validate and convert a MongoDB document ID."""
    try:
        return ObjectId(record_id)
    except (InvalidId, TypeError):
        raise ValueError("Invalid MongoDB document ID") from None


def _normalize_resource(document: Optional[dict]) -> Optional[dict]:
    """
    Add frontend-friendly aliases without deleting the original database
    fields. This lets existing MongoDB documents continue to work.
    """
    resource = serialize_document(document)
    if resource is None:
        return None

    resource.setdefault("cacheKey", resource.get("id"))
    resource.setdefault(
        "type",
        resource.get("resource_type", resource.get("category", "")),
    )
    resource.setdefault("subjectCode", resource.get("subject_code", ""))
    resource.setdefault("fileType", resource.get("file_type", "PDF"))
    resource.setdefault("fileUrl", resource.get("file_url", ""))
    resource.setdefault(
        "uploadedAt",
        resource.get("uploaded_at", resource.get("created_at")),
    )
    resource.setdefault("accessCount", resource.get("access_count", 0))
    return resource


def get_resource(resource_id: str) -> Optional[dict]:
    """Get one resource by MongoDB ID; invalid IDs return None."""
    try:
        document = resources_collection.find_one(
            {"_id": _object_id(resource_id)}
        )
    except ValueError:
        return None
    return _normalize_resource(document)


def get_all_resources(
    subject: Optional[str] = None,
    semester: Optional[int] = None,
    unit: Optional[int] = None,
    resource_type: Optional[str] = None,
    search_text: Optional[str] = None,
    sort: str = "recent",
) -> list[dict]:
    """
    List resources with optional frontend filters.

    Existing calls with no arguments remain valid. Both the newer frontend
    field names and the teammate's older field names are supported.
    """
    query: dict[str, Any] = {}

    if subject:
        query["$or"] = [
            {"subject": subject},
            {"subject_id": subject},
            {"subjectCode": subject},
            {"subject_code": subject},
        ]

    if semester is not None:
        query["semester"] = semester

    if unit is not None:
        query["unit"] = unit

    if resource_type:
        query["$and"] = query.get("$and", []) + [{
            "$or": [
                {"type": resource_type},
                {"resource_type": resource_type},
                {"category": resource_type},
            ]
        }]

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

    cursor = resources_collection.find(query).sort(sort_fields)
    return [
        resource
        for document in cursor
        if (resource := _normalize_resource(document)) is not None
    ]


def search_resources(
    search_text: Optional[str] = None,
    subject_id: Optional[str] = None,
    category: Optional[str] = None,
    resource_type: Optional[str] = None,
    semester: Optional[int] = None,
    unit: Optional[int] = None,
    sort: str = "recent",
) -> list[dict]:
    """Backward-compatible search helper with additional frontend filters."""
    return get_all_resources(
        subject=subject_id,
        semester=semester,
        unit=unit,
        resource_type=resource_type or category,
        search_text=search_text,
        sort=sort,
    )


def add_resource(data: dict) -> str:
    """Insert resource metadata and return its MongoDB ID.

    Store a file path/URL in MongoDB, not the PDF bytes themselves.
    """
    if not isinstance(data, dict) or not data:
        raise ValueError("Resource data must be a non-empty dictionary")

    resource_data = dict(data)
    resource_data.pop("_id", None)
    now = datetime.now(timezone.utc)
    resource_data.setdefault("created_at", now)
    resource_data.setdefault("uploadedAt", now)
    resource_data.setdefault("accessCount", 0)

    result = resources_collection.insert_one(resource_data)
    return str(result.inserted_id)


def update_resource(resource_id: str, data: dict) -> bool:
    """Update resource metadata. MongoDB's _id cannot be changed."""
    if not isinstance(data, dict) or not data:
        return False

    update_data = dict(data)
    update_data.pop("_id", None)
    update_data.pop("id", None)

    if not update_data:
        return False

    try:
        result = resources_collection.update_one(
            {"_id": _object_id(resource_id)},
            {"$set": update_data},
        )
        return result.matched_count > 0
    except ValueError:
        return False


def delete_resource(resource_id: str) -> bool:
    """Delete a resource by MongoDB ID."""
    try:
        result = resources_collection.delete_one(
            {"_id": _object_id(resource_id)}
        )
        return result.deleted_count > 0
    except ValueError:
        return False


def get_subjects() -> list[dict]:
    return [
        serialize_document(document)
        for document in subjects_collection.find().sort("name", ASCENDING)
    ]


def add_subject(data: dict) -> str:
    if not isinstance(data, dict) or not data:
        raise ValueError("Subject data must be a non-empty dictionary")
    result = subjects_collection.insert_one(dict(data))
    return str(result.inserted_id)


def get_notices() -> list[dict]:
    return [
        serialize_document(document)
        for document in notices_collection.find().sort(
            [("created_at", DESCENDING), ("date", DESCENDING)]
        )
    ]


def add_notice(data: dict) -> str:
    if not isinstance(data, dict) or not data:
        raise ValueError("Notice data must be a non-empty dictionary")
    notice_data = dict(data)
    notice_data.setdefault("created_at", datetime.now(timezone.utc))
    result = notices_collection.insert_one(notice_data)
    return str(result.inserted_id)


def get_timetable() -> list[dict]:
    return [
        serialize_document(document)
        for document in timetables_collection.find().sort(
            [("day_order", ASCENDING), ("time", ASCENDING)]
        )
    ]


def add_timetable(data: dict) -> str:
    if not isinstance(data, dict) or not data:
        raise ValueError("Timetable data must be a non-empty dictionary")
    result = timetables_collection.insert_one(dict(data))
    return str(result.inserted_id)


def close_connection() -> None:
    """Close the shared MongoDB client during application shutdown."""
    client.close()

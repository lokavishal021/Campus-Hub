"""Business logic for campus timetable and announcement feeds."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from app.interfaces import mongo_repository
from app.schemas.campus import (
    Announcement,
    AnnouncementListResponse,
    TimetableEntry,
    TimetableListResponse,
)


def _coerce_timetable_entry(raw: dict[str, Any]) -> TimetableEntry:
    """Normalize a MongoDB timetable document to ``TimetableEntry``."""
    doc = dict(raw)
    doc["id"] = str(doc.get("id") or doc.get("_id") or "")
    doc["day"] = str(doc.get("day") or "")
    doc["time"] = str(doc.get("time") or "")
    doc["subjectCode"] = str(doc.get("subjectCode") or doc.get("subject_code") or "")
    doc["subject"] = str(doc.get("subject") or "")
    doc["room"] = str(doc.get("room") or "")
    doc["faculty"] = str(doc.get("faculty") or "")
    doc["type"] = str(doc.get("type") or "Lecture")
    return TimetableEntry(**doc)


def _coerce_announcement(raw: dict[str, Any]) -> Announcement:
    """Normalize a MongoDB notice document to ``Announcement``."""
    doc = dict(raw)
    doc["id"] = str(doc.get("id") or doc.get("_id") or "")
    doc["title"] = str(doc.get("title") or "")
    doc["category"] = str(doc.get("category") or "Academic")

    date_val = doc.get("date")
    if not date_val and doc.get("created_at") is not None:
        created_at = doc["created_at"]
        date_val = (
            created_at.strftime("%Y-%m-%d")
            if isinstance(created_at, datetime)
            else str(created_at)[:10]
        )
    doc["date"] = str(date_val or "")
    doc["priority"] = str(doc.get("priority") or "medium")
    doc["summary"] = str(
        doc.get("summary") or doc.get("description") or doc.get("content") or ""
    )
    doc["author"] = str(doc.get("author") or "")
    return Announcement(**doc)


class CampusService:
    """Service reading timetable and announcement records from MongoDB."""

    def __init__(self, *, repository: Any = mongo_repository) -> None:
        self._repository = repository

    def get_timetable(self) -> TimetableListResponse:
        """Fetch all timetable entries formatted for the React frontend."""
        docs = self._repository.get_timetable()
        return TimetableListResponse(
            classes=[_coerce_timetable_entry(doc) for doc in docs]
        )

    def get_announcements(self) -> AnnouncementListResponse:
        """Fetch all campus notices formatted as announcements."""
        docs = self._repository.get_notices()
        return AnnouncementListResponse(
            announcements=[_coerce_announcement(doc) for doc in docs]
        )

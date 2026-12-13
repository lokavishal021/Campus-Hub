"""Pydantic schemas for campus timetable and announcements."""

from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class TimetableEntry(BaseModel):
    """Single class schedule entry."""

    model_config = ConfigDict(extra="allow")

    id: str
    day: str
    time: str
    subjectCode: str
    subject: str
    room: str
    faculty: str
    type: str
    day_order: Optional[int] = None


class TimetableListResponse(BaseModel):
    """Response payload for ``GET /api/timetable``."""

    classes: list[TimetableEntry] = Field(default_factory=list)


class Announcement(BaseModel):
    """Campus announcement / notice entry."""

    model_config = ConfigDict(extra="allow")

    id: str
    title: str
    category: str
    date: str
    priority: str = "medium"
    summary: str
    author: str = ""


class AnnouncementListResponse(BaseModel):
    """Response payload for ``GET /api/announcements``."""

    announcements: list[Announcement] = Field(default_factory=list)

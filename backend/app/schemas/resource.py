"""Pydantic schemas for academic resources and subjects."""

import json
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.cache import CacheEvent


class Resource(BaseModel):
    """Normalized academic resource metadata matching the React frontend contract."""

    model_config = ConfigDict(extra="allow", populate_by_name=True)

    id: str
    cacheKey: str
    title: str
    subject: str
    subjectCode: str = ""
    semester: str = ""
    unit: str = ""
    type: str = ""
    fileType: str = "PDF"
    fileExtension: Optional[str] = None
    mimeType: Optional[str] = None
    fileName: Optional[str] = None
    fileSize: str = ""
    pages: int = Field(default=0, ge=0)
    author: str = ""
    uploadedAt: str = ""
    accessCount: int = Field(default=0, ge=0)
    tags: list[str] = Field(default_factory=list)
    accent: str = "indigo"
    description: str = ""
    fileUrl: str = ""
    previewHighlights: list[str] = Field(default_factory=list)


class ResourceCreate(BaseModel):
    """Metadata schema for creating/uploading a new academic resource."""

    title: str = Field(..., min_length=1)
    subject: str = Field(..., min_length=1)
    subjectCode: str = "CS400"
    semester: str = "Sem 4"
    unit: str = "Unit 1"
    type: str = "Notes"
    author: str = "Student Contributor"
    description: str = ""
    tags: list[str] = Field(default_factory=list)

    @field_validator("title", "subject", mode="before")
    @classmethod
    def strip_required_text(cls, value: object) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Field must be a non-empty string.")
        return value.strip()

    @field_validator("subjectCode", "semester", "unit", "type", "author", "description", mode="before")
    @classmethod
    def strip_optional_text(cls, value: object) -> str:
        if value is None:
            return ""
        return str(value).strip()

    @field_validator("tags", mode="before")
    @classmethod
    def parse_tags(cls, value: Any) -> list[str]:
        if value is None or value == "":
            return []
        if isinstance(value, str):
            raw = value.strip()
            if raw.startswith("["):
                try:
                    parsed = json.loads(raw)
                    if isinstance(parsed, list):
                        return [str(t).strip() for t in parsed if str(t).strip()]
                except json.JSONDecodeError:
                    pass
            return [part.strip() for part in raw.split(",") if part.strip()]
        if isinstance(value, (list, tuple)):
            return [str(t).strip() for t in value if str(t).strip()]
        raise ValueError("Tags must be a list of strings or a JSON/comma-separated string.")


class ResourceUpdate(BaseModel):
    """Metadata schema for updating an existing academic resource."""

    title: Optional[str] = None
    subject: Optional[str] = None
    subjectCode: Optional[str] = None
    semester: Optional[str] = None
    unit: Optional[str] = None
    type: Optional[str] = None
    author: Optional[str] = None
    description: Optional[str] = None
    tags: Optional[list[str]] = None

    @field_validator("title", "subject", mode="before")
    @classmethod
    def strip_required_if_present(cls, value: object) -> Optional[str]:
        if value is None:
            return None
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Field must be a non-empty string.")
        return value.strip()

    @field_validator(
        "subjectCode",
        "semester",
        "unit",
        "type",
        "author",
        "description",
        mode="before",
    )
    @classmethod
    def strip_optional_if_present(cls, value: object) -> Optional[str]:
        if value is None:
            return None
        return str(value).strip()

    @field_validator("tags", mode="before")
    @classmethod
    def parse_optional_tags(cls, value: Any) -> Optional[list[str]]:
        if value is None:
            return None
        return ResourceCreate.parse_tags(value)


class ResourceResponse(BaseModel):
    """Response payload for single-resource access and resource upload."""

    resource: Resource
    cacheEvent: Optional[CacheEvent] = None


class ResourceDeleteResponse(BaseModel):
    """Response payload confirming resource deletion."""

    deleted: bool = True
    id: str
    cacheKey: str
    message: str = "Resource deleted successfully."


class ResourceListResponse(BaseModel):
    """Response payload for listing academic resources."""

    resources: list[Resource] = Field(default_factory=list)


class Subject(BaseModel):
    """Academic subject schema."""

    model_config = ConfigDict(extra="allow")

    id: Optional[str] = None
    name: str = Field(..., min_length=1)
    code: str = Field(..., min_length=1)
    semester: str = ""

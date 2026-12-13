"""Resource catalog, cache-through access, and PDF upload endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import ValidationError
from pymongo.errors import PyMongoError

from app.api.dependencies import get_resource_service
from app.schemas.resource import ResourceCreate, ResourceListResponse, ResourceResponse
from app.services.file_storage import FileValidationError
from app.services.resource_service import ResourceService

router = APIRouter(prefix="/resources", tags=["Resources"])


@router.get(
    "",
    response_model=ResourceListResponse,
    summary="List academic resources with optional filters and sorting",
)
def list_resources(
    subject: Optional[str] = None,
    semester: Optional[str] = None,
    unit: Optional[str] = None,
    type: Optional[str] = None,
    search: Optional[str] = None,
    sort: str = "recent",
    service: ResourceService = Depends(get_resource_service),
) -> ResourceListResponse:
    """Return filtered and sorted academic resources."""
    try:
        return service.list_resources(
            subject=subject,
            semester=semester,
            unit=unit,
            resource_type=type,
            search=search,
            sort=sort,
        )
    except PyMongoError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service is unavailable.",
        ) from exc


@router.get(
    "/{resource_id}",
    response_model=ResourceResponse,
    summary="Fetch a single resource through the active cache engine",
)
def get_resource(
    resource_id: str,
    service: ResourceService = Depends(get_resource_service),
) -> ResourceResponse:
    """Fetch a resource by MongoDB ObjectId or cacheKey with cache telemetry."""
    try:
        result = service.get_resource(resource_id)
    except PyMongoError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service is unavailable.",
        ) from exc

    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resource not found.",
        )
    return result


@router.post(
    "",
    response_model=ResourceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a new PDF academic resource",
)
async def upload_resource(
    file: UploadFile = File(...),
    title: str = Form(...),
    subject: str = Form(...),
    subjectCode: str = Form("CS400"),
    semester: str = Form("Sem 4"),
    unit: str = Form("Unit 1"),
    type: str = Form("Notes"),
    author: str = Form("Student Contributor"),
    description: str = Form(""),
    tags: str = Form("[]"),
    service: ResourceService = Depends(get_resource_service),
) -> ResourceResponse:
    """Validate and store a PDF upload and save resource metadata in MongoDB."""
    try:
        metadata = ResourceCreate(
            title=title,
            subject=subject,
            subjectCode=subjectCode,
            semester=semester,
            unit=unit,
            type=type,
            author=author,
            description=description,
            tags=tags,
        )
        content = await file.read()
        return service.create_resource_upload(
            filename=file.filename or "",
            content=content,
            content_type=file.content_type,
            metadata=metadata,
        )
    except (FileValidationError, ValidationError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except PyMongoError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service is unavailable.",
        ) from exc

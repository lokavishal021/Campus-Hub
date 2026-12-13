"""Resource catalog, cache-through access, upload, update, and delete endpoints."""

from json import JSONDecodeError
from typing import Any, Optional

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Request,
    UploadFile,
    status,
)
from pydantic import ValidationError
from pymongo.errors import PyMongoError
from starlette.datastructures import UploadFile as StarletteUploadFile

from app.api.dependencies import get_resource_service
from app.schemas.resource import (
    ResourceCreate,
    ResourceDeleteResponse,
    ResourceListResponse,
    ResourceResponse,
    ResourceUpdate,
)
from app.services.file_storage import FileValidationError
from app.services.resource_service import ResourceService

router = APIRouter(prefix="/resources", tags=["Resources"])

_UPDATE_FORM_FIELDS = (
    "title",
    "subject",
    "subjectCode",
    "semester",
    "unit",
    "type",
    "author",
    "description",
    "tags",
)


async def _parse_resource_update_request(
    request: Request,
) -> tuple[ResourceUpdate, Optional[str], Optional[bytes], Optional[str]]:
    """Parse ``application/json`` or ``multipart/form-data`` update payloads."""
    content_type_header = (request.headers.get("content-type") or "").lower()

    if "application/json" in content_type_header:
        try:
            body = await request.json()
        except (JSONDecodeError, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid JSON payload.",
            ) from exc
        if not isinstance(body, dict):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="JSON request body must be an object.",
            )
        return ResourceUpdate(**body), None, None, None

    form = await request.form()
    try:
        fields: dict[str, Any] = {}
        for key in _UPDATE_FORM_FIELDS:
            if key in form:
                value = form.get(key)
                if isinstance(value, str):
                    fields[key] = value

        file_obj = form.get("file")
        filename: Optional[str] = None
        content: Optional[bytes] = None
        file_content_type: Optional[str] = None

        if isinstance(file_obj, (UploadFile, StarletteUploadFile)) and (
            file_obj.filename is not None and file_obj.filename != ""
        ):
            filename = file_obj.filename
            content = await file_obj.read()
            file_content_type = file_obj.content_type

        return ResourceUpdate(**fields), filename, content, file_content_type
    finally:
        await form.close()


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
    summary="Upload a new academic resource file",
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
    """Validate and store an uploaded file and save resource metadata in MongoDB."""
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


@router.put(
    "/{resource_id}",
    response_model=ResourceResponse,
    summary="Update resource metadata and optionally replace its uploaded file",
)
@router.patch(
    "/{resource_id}",
    response_model=ResourceResponse,
    summary="Partially update resource metadata and optionally replace its uploaded file",
)
async def update_resource(
    resource_id: str,
    request: Request,
    service: ResourceService = Depends(get_resource_service),
) -> ResourceResponse:
    """Update an existing academic resource, invalidate cache, and return it."""
    try:
        metadata, filename, content, file_content_type = (
            await _parse_resource_update_request(request)
        )
        result = service.update_resource(
            resource_id,
            metadata=metadata,
            filename=filename,
            content=content,
            content_type=file_content_type,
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

    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resource not found.",
        )
    return result


@router.delete(
    "/{resource_id}",
    response_model=ResourceDeleteResponse,
    summary="Delete a resource, invalidate its cache, and remove its uploaded file",
)
def delete_resource(
    resource_id: str,
    service: ResourceService = Depends(get_resource_service),
) -> ResourceDeleteResponse:
    """Delete an academic resource from MongoDB and clean up its uploaded file."""
    try:
        result = service.delete_resource(resource_id)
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

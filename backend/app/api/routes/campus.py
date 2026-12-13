"""Timetable and announcements endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from pymongo.errors import PyMongoError

from app.api.dependencies import get_campus_service
from app.schemas.campus import AnnouncementListResponse, TimetableListResponse
from app.services.campus_service import CampusService

router = APIRouter(tags=["Campus"])


@router.get(
    "/timetable",
    response_model=TimetableListResponse,
    summary="Get class timetable entries",
)
def get_timetable(
    service: CampusService = Depends(get_campus_service),
) -> TimetableListResponse:
    """Return class timetable records formatted for the frontend."""
    try:
        return service.get_timetable()
    except PyMongoError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service is unavailable.",
        ) from exc


@router.get(
    "/announcements",
    response_model=AnnouncementListResponse,
    summary="Get campus announcements",
)
def get_announcements(
    service: CampusService = Depends(get_campus_service),
) -> AnnouncementListResponse:
    """Return campus notices formatted as announcements."""
    try:
        return service.get_announcements()
    except PyMongoError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service is unavailable.",
        ) from exc

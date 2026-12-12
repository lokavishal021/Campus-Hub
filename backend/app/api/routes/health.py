"""Health-check endpoints for verifying the backend service is running."""

from fastapi import APIRouter

from app.core.config import settings

router = APIRouter(tags=["Health"])


@router.get("/health", summary="Check backend service health")
def health_check() -> dict[str, str]:
    """Return basic service status and application metadata."""
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
    }

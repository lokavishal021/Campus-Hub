"""FastAPI application entry point for Smart Campus Hub."""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncIterator

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import api_router, frontend_api_router
from app.core.config import settings
from app.interfaces import mongo_repository
from app.services.benchmark_service import BenchmarkService
from app.services.cache_service import CacheService
from app.services.campus_service import CampusService
from app.services.resource_service import ResourceService


@asynccontextmanager
async def _lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Ensure the shared MongoDB client closes cleanly on app shutdown."""
    try:
        yield
    finally:
        mongo_repository.close_connection()


def _mount_frontend_spa(application: FastAPI, dist_dir: Path) -> None:
    """Serve the built React/Vite SPA from FastAPI when ``frontend/dist`` exists."""
    resolved_dist = dist_dir.resolve()
    index_file = resolved_dist / "index.html"
    if not index_file.is_file():
        return

    assets_dir = resolved_dist / "assets"
    if assets_dir.is_dir():
        application.mount(
            "/assets",
            StaticFiles(directory=str(assets_dir)),
            name="frontend-assets",
        )

    @application.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str) -> FileResponse:
        normalized = full_path.lstrip("/")
        if (
            normalized == "api"
            or normalized.startswith("api/")
            or normalized == "uploads"
            or normalized.startswith("uploads/")
        ):
            raise HTTPException(status_code=404, detail="Not Found")

        if normalized:
            candidate = (resolved_dist / normalized).resolve()
            if candidate.is_relative_to(resolved_dist) and candidate.is_file():
                return FileResponse(candidate)

        return FileResponse(index_file)


def create_app(
    *,
    upload_dir: Path | None = None,
    base_url: str | None = None,
    repository: Any = mongo_repository,
    cache_service: CacheService | None = None,
    frontend_dist: Path | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    application = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="Backend API for Smart Campus Hub with FIFO, LRU, and LFU caching.",
        lifespan=_lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    resolved_upload_dir = settings.upload_path if upload_dir is None else Path(upload_dir)
    resolved_upload_dir.mkdir(parents=True, exist_ok=True)
    application.mount(
        "/uploads",
        StaticFiles(directory=str(resolved_upload_dir)),
        name="uploads",
    )

    active_cache = (
        cache_service
        if cache_service is not None
        else CacheService(repository=repository)
    )
    application.state.cache_service = active_cache
    application.state.resource_service = ResourceService(
        cache_service=active_cache,
        repository=repository,
        upload_dir=resolved_upload_dir,
        base_url=base_url,
    )
    application.state.campus_service = CampusService(repository=repository)
    application.state.benchmark_service = BenchmarkService()

    application.include_router(api_router, prefix=settings.API_PREFIX)
    application.include_router(frontend_api_router, prefix="/api")

    resolved_dist = (
        Path(__file__).resolve().parents[2] / "frontend" / "dist"
        if frontend_dist is None
        else Path(frontend_dist)
    )
    _mount_frontend_spa(application, resolved_dist)
    return application


app = create_app()

"""API router registries."""

from fastapi import APIRouter

from app.api.routes import cache, campus, health, resources

api_router = APIRouter()
api_router.include_router(health.router)

frontend_api_router = APIRouter()
frontend_api_router.include_router(resources.router)
frontend_api_router.include_router(campus.router)
frontend_api_router.include_router(cache.router)

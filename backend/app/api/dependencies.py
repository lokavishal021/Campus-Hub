"""FastAPI dependency providers backed by app.state services."""

from fastapi import Request

from app.services.benchmark_service import BenchmarkService
from app.services.cache_service import CacheService
from app.services.campus_service import CampusService
from app.services.resource_service import ResourceService


def get_cache_service(request: Request) -> CacheService:
    """Return the application's shared ``CacheService``."""
    return request.app.state.cache_service


def get_resource_service(request: Request) -> ResourceService:
    """Return the application's ``ResourceService``."""
    return request.app.state.resource_service


def get_campus_service(request: Request) -> CampusService:
    """Return the application's ``CampusService``."""
    return request.app.state.campus_service


def get_benchmark_service(request: Request) -> BenchmarkService:
    """Return the application's ``BenchmarkService``."""
    return request.app.state.benchmark_service

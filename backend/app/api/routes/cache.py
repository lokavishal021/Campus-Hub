"""Cache intelligence, simulation, and benchmark endpoints."""

from typing import Optional

from fastapi import APIRouter, Body, Depends

from app.api.dependencies import get_benchmark_service, get_cache_service
from app.schemas.cache import (
    BenchmarkRequest,
    BenchmarkResponse,
    CachePolicyUpdate,
    CacheResetRequest,
    CacheSimulationRequest,
    CacheSimulationResponse,
    CacheStats,
)
from app.services.benchmark_service import BenchmarkService
from app.services.cache_service import CacheService

router = APIRouter(tags=["Cache & Benchmarks"])


@router.get(
    "/cache/stats",
    response_model=CacheStats,
    summary="Get live cache statistics, ordered entries, and recent logs",
)
def get_cache_stats(
    service: CacheService = Depends(get_cache_service),
) -> CacheStats:
    """Return active cache telemetry for the Cache Intelligence dashboard."""
    return service.get_stats()


@router.post(
    "/cache/policy",
    response_model=CacheStats,
    summary="Switch active cache policy and/or capacity",
)
def update_cache_policy(
    payload: CachePolicyUpdate,
    service: CacheService = Depends(get_cache_service),
) -> CacheStats:
    """Switch between FIFO, LRU, and LFU and return updated statistics."""
    return service.set_policy(payload.policy, capacity=payload.capacity)


@router.post(
    "/cache/reset",
    response_model=CacheStats,
    summary="Clear cache entries, counters, and event logs",
)
def reset_cache(
    payload: Optional[CacheResetRequest] = Body(default=None),
    service: CacheService = Depends(get_cache_service),
) -> CacheStats:
    """Reset the active cache state and return updated statistics."""
    capacity = payload.capacity if payload is not None else None
    return service.reset_cache(capacity=capacity)


@router.post(
    "/cache/simulate",
    response_model=CacheSimulationResponse,
    summary="Simulate FIFO, LRU, and LFU side-by-side on a key sequence",
)
def simulate_cache(
    payload: CacheSimulationRequest,
    service: CacheService = Depends(get_cache_service),
) -> CacheSimulationResponse:
    """Run an isolated sequence comparison without mutating live cache state."""
    return service.simulate_sequence(
        payload.sequence,
        capacity=payload.capacity,
        policies=payload.policies,
    )


@router.post(
    "/benchmarks/run",
    response_model=BenchmarkResponse,
    summary="Run Recency-Biased vs. Zipfian cache benchmarks",
)
def run_benchmarks(
    payload: BenchmarkRequest = Body(default_factory=BenchmarkRequest),
    service: BenchmarkService = Depends(get_benchmark_service),
) -> BenchmarkResponse:
    """Execute reproducible workload benchmarks across FIFO, LRU, and LFU."""
    return service.run_benchmarks(
        capacity=payload.capacity,
        request_count=payload.requestCount,
    )


@router.get(
    "/benchmarks",
    response_model=BenchmarkResponse,
    summary="Run default Recency-Biased vs. Zipfian cache benchmarks",
)
def get_default_benchmarks(
    service: BenchmarkService = Depends(get_benchmark_service),
) -> BenchmarkResponse:
    """Execute default workload benchmarks for GET contract compatibility."""
    return service.run_benchmarks()

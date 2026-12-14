"""Cache intelligence, simulation, and benchmark endpoints."""

from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException, status

from app.api.dependencies import get_benchmark_service, get_cache_service
from app.schemas.cache import (
    BenchmarkRequest,
    BenchmarkResponse,
    CacheAllStats,
    CacheCompareRequest,
    CachePolicyUpdate,
    CacheResetRequest,
    CacheSimulationRequest,
    CacheSimulationResponse,
    CacheStats,
    MemoryPressureInjectRequest,
    MemoryPressureOptimizeRequest,
    MemoryPressureState,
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


@router.get(
    "/cache/all-stats",
    response_model=CacheAllStats,
    summary="Get preserved per-policy cache snapshots for FIFO, LRU, and LFU",
)
def get_all_cache_stats(
    service: CacheService = Depends(get_cache_service),
) -> CacheAllStats:
    """Return independent preserved telemetry for all three replacement policies."""
    return service.get_all_stats()


@router.post(
    "/cache/policy",
    response_model=CacheStats,
    summary="Switch active cache policy and/or capacity",
)
def update_cache_policy(
    payload: CachePolicyUpdate,
    service: CacheService = Depends(get_cache_service),
) -> CacheStats:
    """Switch between FIFO, LRU, and LFU while preserving other policy states."""
    return service.set_policy(payload.policy, capacity=payload.capacity)


@router.post(
    "/cache/reset",
    response_model=CacheStats,
    summary="Clear active policy cache entries, counters, and event logs",
)
def reset_cache(
    payload: Optional[CacheResetRequest] = Body(default=None),
    service: CacheService = Depends(get_cache_service),
) -> CacheStats:
    """Reset the active policy cache state and return updated statistics."""
    capacity = payload.capacity if payload is not None else None
    return service.reset_cache(capacity=capacity)


@router.post(
    "/cache/reset-all",
    response_model=CacheAllStats,
    summary="Clear all three policy caches, counters, and event logs",
)
def reset_all_caches(
    payload: Optional[CacheResetRequest] = Body(default=None),
    service: CacheService = Depends(get_cache_service),
) -> CacheAllStats:
    """Intentionally reset FIFO, LRU, and LFU states and return all snapshots."""
    capacity = payload.capacity if payload is not None else None
    return service.reset_all(capacity=capacity)


@router.post(
    "/cache/compare",
    response_model=CacheAllStats,
    summary="Execute FIFO, LRU, and LFU independently on the same sequence",
)
def compare_all_policies(
    payload: CacheCompareRequest,
    service: CacheService = Depends(get_cache_service),
) -> CacheAllStats:
    """Run FIFO, LRU, and LFU from empty caches on the exact same request sequence."""
    return service.compare_all(payload.sequence, capacity=payload.capacity)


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
    summary="Run Recency-Biased, Zipfian, and Large Policy Difference cache benchmarks",
)
def run_benchmarks(
    payload: BenchmarkRequest = Body(default_factory=BenchmarkRequest),
    service: BenchmarkService = Depends(get_benchmark_service),
) -> BenchmarkResponse:
    """Execute reproducible workload benchmarks across FIFO, LRU, and LFU."""
    return service.run_benchmarks(
        capacity=payload.capacity,
        request_count=payload.requestCount,
        large_capacity=payload.largeCapacity,
        large_request_count=payload.largeRequestCount,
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


@router.get(
    "/cache/memory-pressure",
    response_model=MemoryPressureState,
    summary="Get Memory Pressure & Cache Optimization demonstration state",
)
def get_memory_pressure_state(
    service: CacheService = Depends(get_cache_service),
) -> MemoryPressureState:
    """Return the current memory pressure simulation and optimization snapshot."""
    return service.get_memory_pressure_state()


@router.post(
    "/cache/memory-pressure/inject",
    response_model=MemoryPressureState,
    summary="Inject a large workload and evaluate memory limit pressure",
)
def inject_memory_pressure_workload(
    payload: MemoryPressureInjectRequest = Body(default_factory=MemoryPressureInjectRequest),
    service: CacheService = Depends(get_cache_service),
) -> MemoryPressureState:
    """Simulate memory usage of an unoptimized workload against a memory limit."""
    return service.inject_large_dataset(
        dataset_size=payload.datasetSize,
        memory_limit_mb=payload.memoryLimitMb,
        cache_capacity=payload.cacheCapacity,
        policy=payload.policy,
    )


@router.post(
    "/cache/memory-pressure/optimize",
    response_model=MemoryPressureState,
    summary="Process injected workload in chunks via bounded cache optimization",
)
def optimize_memory_pressure_workload(
    payload: MemoryPressureOptimizeRequest = Body(default_factory=MemoryPressureOptimizeRequest),
    service: CacheService = Depends(get_cache_service),
) -> MemoryPressureState:
    """Resolve memory pressure by streaming the workload through bounded FIFO/LRU/LFU."""
    try:
        return service.optimize_memory_workload(
            action=payload.action,
            policy=payload.policy,
            cache_capacity=payload.cacheCapacity,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.post(
    "/cache/memory-pressure/reset",
    response_model=MemoryPressureState,
    summary="Reset Memory Pressure & Cache Optimization demonstration state",
)
def reset_memory_pressure_demo(
    service: CacheService = Depends(get_cache_service),
) -> MemoryPressureState:
    """Clear the Memory Pressure & Cache Optimization demo back to idle."""
    return service.reset_memory_demo()

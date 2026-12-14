"""Pydantic schemas for cache telemetry, configuration, simulation, and benchmarks."""

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

SUPPORTED_POLICIES = ("FIFO", "LRU", "LFU")


def _normalize_policy_name(value: object) -> str:
    """Validate and normalize a cache policy identifier."""
    if not isinstance(value, str):
        raise ValueError("Policy must be a string: FIFO, LRU, or LFU.")
    normalized = value.strip().upper()
    if normalized not in SUPPORTED_POLICIES:
        raise ValueError(
            f"Unsupported policy {value!r}. Choose from: {', '.join(SUPPORTED_POLICIES)}."
        )
    return normalized


class CacheEvent(BaseModel):
    """Cache resolution event returned alongside resource access responses."""

    step: int = Field(default=0, ge=0)
    key: str
    title: str = ""
    policy: Literal["FIFO", "LRU", "LFU"]
    status: Literal["HIT", "MISS"]
    evictedKey: Optional[str] = None
    latencyMs: float = Field(..., ge=0.0)
    timestamp: str


class CacheEntryInfo(BaseModel):
    """Metadata for a single entry currently stored in the active cache."""

    key: str
    title: str = ""
    frequency: int = Field(default=1, ge=1)
    insertedOrder: int = Field(default=0, ge=0)
    recencyRank: Optional[int] = Field(default=None, ge=1)
    position: Optional[int] = Field(default=None, ge=1)
    rank: Optional[int] = Field(default=None, ge=1)
    nextToEvict: bool = False
    lastAccessed: str = ""


class CacheLogEntry(BaseModel):
    """Entry in the recent cache request stream."""

    step: int = Field(..., ge=1)
    key: str
    title: str = ""
    status: Literal["HIT", "MISS"]
    evictedKey: Optional[str] = None
    policy: Literal["FIFO", "LRU", "LFU"]
    latencyMs: float = Field(..., ge=0.0)
    timestamp: str = ""


class CacheStats(BaseModel):
    """Live snapshot of cache engine statistics, active entries, and recent logs."""

    policy: Literal["FIFO", "LRU", "LFU"]
    capacity: int = Field(..., ge=1)
    hits: int = Field(default=0, ge=0)
    misses: int = Field(default=0, ge=0)
    hitRate: float = Field(default=0.0, ge=0.0, le=100.0)
    evictions: int = Field(default=0, ge=0)
    avgLatencyMs: float = Field(default=0.0, ge=0.0)
    entries: list[CacheEntryInfo] = Field(default_factory=list)
    recentLogs: list[CacheLogEntry] = Field(default_factory=list)
    sequence: list[str] = Field(default_factory=list)
    hasExecuted: bool = False
    source: str = "live"


class CacheAllStats(BaseModel):
    """Preserved per-policy live cache snapshots for side-by-side comparison."""

    activePolicy: Literal["FIFO", "LRU", "LFU"]
    capacity: int = Field(..., ge=1)
    policies: dict[str, CacheStats] = Field(default_factory=dict)
    comparedSequence: list[str] = Field(default_factory=list)
    source: str = "live"


class CacheCompareRequest(BaseModel):
    """Request payload to run FIFO, LRU, and LFU independently on the same sequence."""

    capacity: int = Field(default=4, ge=1, le=100)
    sequence: list[str] = Field(..., min_length=1)

    @field_validator("capacity", mode="before")
    @classmethod
    def reject_bool_capacity(cls, value: object) -> object:
        if isinstance(value, bool):
            raise ValueError("Capacity must be an integer, not a boolean.")
        return value

    @field_validator("sequence")
    @classmethod
    def clean_sequence(cls, value: list[str]) -> list[str]:
        cleaned = [item.strip() for item in value if isinstance(item, str) and item.strip()]
        if not cleaned:
            raise ValueError("Sequence must contain at least one non-empty cache key.")
        return cleaned


class CachePolicyUpdate(BaseModel):
    """Request payload for switching the active cache policy and/or capacity."""

    policy: Literal["FIFO", "LRU", "LFU"]
    capacity: Optional[int] = Field(default=None, ge=1, le=1000)

    @field_validator("policy", mode="before")
    @classmethod
    def validate_policy(cls, value: object) -> str:
        return _normalize_policy_name(value)

    @field_validator("capacity", mode="before")
    @classmethod
    def reject_bool_capacity(cls, value: object) -> object:
        if isinstance(value, bool):
            raise ValueError("Capacity must be an integer, not a boolean.")
        return value


class CacheResetRequest(BaseModel):
    """Optional request payload for resetting cache entries and counters."""

    capacity: Optional[int] = Field(default=None, ge=1, le=1000)

    @field_validator("capacity", mode="before")
    @classmethod
    def reject_bool_capacity(cls, value: object) -> object:
        if isinstance(value, bool):
            raise ValueError("Capacity must be an integer, not a boolean.")
        return value


class CacheSimulationRequest(BaseModel):
    """Request payload to compare cache policies on an identical key sequence."""

    capacity: int = Field(default=4, ge=1, le=100)
    sequence: list[str] = Field(..., min_length=1)
    policies: list[Literal["FIFO", "LRU", "LFU"]] = Field(
        default_factory=lambda: ["FIFO", "LRU", "LFU"]
    )

    @field_validator("capacity", mode="before")
    @classmethod
    def reject_bool_capacity(cls, value: object) -> object:
        if isinstance(value, bool):
            raise ValueError("Capacity must be an integer, not a boolean.")
        return value

    @field_validator("sequence")
    @classmethod
    def clean_sequence(cls, value: list[str]) -> list[str]:
        cleaned = [item.strip() for item in value if isinstance(item, str) and item.strip()]
        if not cleaned:
            raise ValueError("Sequence must contain at least one non-empty cache key.")
        return cleaned

    @field_validator("policies", mode="before")
    @classmethod
    def validate_policies(cls, value: object) -> list[str]:
        if value is None:
            return list(SUPPORTED_POLICIES)
        if not isinstance(value, list) or not value:
            raise ValueError("Policies must be a non-empty list.")
        normalized: list[str] = []
        for item in value:
            pol = _normalize_policy_name(item)
            if pol not in normalized:
                normalized.append(pol)
        return normalized


class CacheSimulationStepState(BaseModel):
    """State of a single cache slot at a simulation step."""

    key: str
    frequency: int = Field(default=1, ge=1)
    nextToEvict: bool = False


class CacheSimulationTraceStep(BaseModel):
    """Per-step execution trace entry for policy comparison debugging."""

    step: int = Field(..., ge=1)
    key: str
    status: Literal["HIT", "MISS"]
    evicted: Optional[str] = None
    state: list[CacheSimulationStepState] = Field(default_factory=list)


class CacheSimulationPolicyResult(BaseModel):
    """Aggregated simulation metrics and trace for a single policy."""

    hits: int = Field(default=0, ge=0)
    misses: int = Field(default=0, ge=0)
    hitRate: float = Field(default=0.0, ge=0.0, le=100.0)
    evictions: int = Field(default=0, ge=0)
    executionTimeMs: float = Field(default=0.0, ge=0.0)
    finalEntries: list[CacheEntryInfo] = Field(default_factory=list)
    trace: list[CacheSimulationTraceStep] = Field(default_factory=list)


class CacheSimulationResponse(BaseModel):
    """Side-by-side policy simulation response."""

    capacity: int = Field(..., ge=1)
    totalRequests: int = Field(..., ge=0)
    results: dict[str, CacheSimulationPolicyResult]


class BenchmarkRequest(BaseModel):
    """Request payload for running Recency-Biased, Zipfian, and Large Policy Difference benchmarks."""

    model_config = ConfigDict(extra="ignore")

    capacity: int = Field(default=5, ge=1, le=100)
    requestCount: int = Field(default=600, ge=10, le=50000)
    largeCapacity: int = Field(default=2, ge=1, le=2)
    largeRequestCount: int = Field(default=10000, ge=10, le=50000)

    @field_validator("capacity", "requestCount", "largeCapacity", "largeRequestCount", mode="before")
    @classmethod
    def reject_bool_numbers(cls, value: object) -> object:
        if isinstance(value, bool):
            raise ValueError("Value must be an integer, not a boolean.")
        return value


class BenchmarkPolicyMetrics(BaseModel):
    """Measured cache performance metrics for one policy on a benchmark workload."""

    hits: int = Field(default=0, ge=0)
    misses: int = Field(default=0, ge=0)
    hitRate: float = Field(default=0.0, ge=0.0, le=100.0)
    missRate: float = Field(default=0.0, ge=0.0, le=100.0)
    evictions: int = Field(default=0, ge=0)
    executionTimeMs: float = Field(default=0.0, ge=0.0)


class BenchmarkWorkloadResult(BaseModel):
    """Measured FIFO/LRU/LFU comparison for a single workload."""

    label: str
    description: str
    capacity: Optional[int] = Field(default=None, ge=1)
    requestCount: Optional[int] = Field(default=None, ge=1)
    keys: Optional[list[str]] = None
    metrics: dict[str, BenchmarkPolicyMetrics]


class BenchmarkCapacityPoint(BaseModel):
    """Hit rates across cache capacities for scaling charts."""

    capacity: int = Field(..., ge=1)
    recencyFIFO: float = Field(..., ge=0.0, le=100.0)
    recencyLRU: float = Field(..., ge=0.0, le=100.0)
    recencyLFU: float = Field(..., ge=0.0, le=100.0)
    zipfFIFO: float = Field(..., ge=0.0, le=100.0)
    zipfLRU: float = Field(..., ge=0.0, le=100.0)
    zipfLFU: float = Field(..., ge=0.0, le=100.0)


class BenchmarkResponse(BaseModel):
    """Response payload matching ``BenchmarkResultsPage.jsx``."""

    capacity: int = Field(..., ge=1)
    requestCount: int = Field(..., ge=1)
    largeCapacity: int = Field(default=2, ge=1)
    largeRequestCount: int = Field(default=10000, ge=1)
    source: str = "live"
    workloads: dict[str, BenchmarkWorkloadResult]
    capacityScaling: list[BenchmarkCapacityPoint]


class MemoryPressureInjectRequest(BaseModel):
    """Request payload to simulate injecting a large workload against a memory limit."""

    datasetSize: int = Field(default=10000, ge=100, le=50000)
    memoryLimitMb: float = Field(default=64.0, ge=4.0, le=2048.0)
    cacheCapacity: int = Field(default=16, ge=2, le=128)
    policy: Literal["FIFO", "LRU", "LFU"] = "LRU"

    @field_validator("datasetSize", "memoryLimitMb", "cacheCapacity", mode="before")
    @classmethod
    def reject_bool_values(cls, value: object) -> object:
        if isinstance(value, bool):
            raise ValueError("Numeric configuration fields must not be booleans.")
        return value

    @field_validator("policy", mode="before")
    @classmethod
    def validate_policy(cls, value: object) -> str:
        return _normalize_policy_name(value)


class MemoryPressureOptimizeRequest(BaseModel):
    """Request payload to resolve memory pressure via bounded chunked caching."""

    action: Literal["enable_cache", "optimize_policy", "compare_all"] = "optimize_policy"
    policy: Optional[Literal["FIFO", "LRU", "LFU"]] = None
    cacheCapacity: Optional[int] = Field(default=None, ge=2, le=128)

    @field_validator("cacheCapacity", mode="before")
    @classmethod
    def reject_bool_capacity(cls, value: object) -> object:
        if isinstance(value, bool):
            raise ValueError("Capacity must be an integer, not a boolean.")
        return value

    @field_validator("policy", mode="before")
    @classmethod
    def validate_optional_policy(cls, value: object) -> Optional[str]:
        if value is None:
            return None
        return _normalize_policy_name(value)


class MemoryPolicyOutcome(BaseModel):
    """Execution telemetry for one cache policy processing the chunked workload."""

    policy: Literal["FIFO", "LRU", "LFU"]
    cacheCapacity: int = Field(..., ge=2)
    hits: int = Field(default=0, ge=0)
    misses: int = Field(default=0, ge=0)
    evictions: int = Field(default=0, ge=0)
    hitRate: float = Field(default=0.0, ge=0.0, le=100.0)
    processedRequests: int = Field(default=0, ge=0)
    chunksProcessed: int = Field(default=0, ge=0)
    memoryUsageAfterMb: float = Field(default=0.0, ge=0.0)
    executionTimeMs: float = Field(default=0.0, ge=0.0)
    retainedKeys: list[str] = Field(default_factory=list)


class MemoryPressureState(BaseModel):
    """Full demonstration snapshot for Memory Pressure & Cache Optimization."""

    status: Literal[
        "IDLE",
        "PRESSURE_DETECTED",
        "WITHIN_LIMIT",
        "CACHE_ENABLED",
        "OPTIMIZED",
        "OPTIMIZATION_FAILED",
    ] = "IDLE"
    memoryStatus: Literal["IDLE", "WITHIN_LIMIT", "EXCEEDED", "OPTIMIZED"] = "IDLE"
    cacheStatus: Literal["DISABLED", "ENABLED", "OPTIMIZED"] = "DISABLED"
    datasetSize: int = Field(default=0, ge=0)
    keyPoolSize: int = Field(default=0, ge=0)
    memoryLimitMb: float = Field(default=64.0, gt=0.0)
    chunkSize: int = Field(default=250, ge=1)
    chunksProcessed: int = Field(default=0, ge=0)
    cacheCapacity: int = Field(default=16, ge=2)
    selectedPolicy: Literal["FIFO", "LRU", "LFU"] = "LRU"
    memoryUsageBeforeMb: float = Field(default=0.0, ge=0.0)
    memoryUsageAfterMb: Optional[float] = Field(default=None, ge=0.0)
    memorySavedMb: float = Field(default=0.0, ge=0.0)
    memoryReductionPct: float = Field(default=0.0, ge=0.0, le=100.0)
    memoryExceeded: bool = False
    errorMessage: str = ""
    activeResult: Optional[MemoryPolicyOutcome] = None
    policyComparisons: dict[str, MemoryPolicyOutcome] = Field(default_factory=dict)
    source: str = "live"

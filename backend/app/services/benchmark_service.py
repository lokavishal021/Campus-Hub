"""Benchmark service measuring FIFO, LRU, and LFU on realistic workloads."""

from __future__ import annotations

import random
from time import perf_counter

from app.cache import CacheManager
from app.schemas.cache import (
    BenchmarkCapacityPoint,
    BenchmarkPolicyMetrics,
    BenchmarkResponse,
    BenchmarkWorkloadResult,
)

_MISSING = object()
_POLICIES = ("FIFO", "LRU", "LFU")
_SCALING_CAPACITIES = (2, 3, 4, 5, 6, 8, 10)


def generate_recency_workload(
    num_requests: int = 600,
    pool_size: int = 24,
    capacity: int = 5,
    *,
    seed: int = 2026,
) -> list[str]:
    """Generate a phase-shifting recency-biased academic access sequence."""
    rng = random.Random(seed)
    working_set_size = max(2, min(capacity, 4))
    max_start = max(1, pool_size - working_set_size)
    window_start = 0
    sequence: list[str] = []

    for idx in range(num_requests):
        if idx > 0 and idx % 45 == 0:
            window_start = (window_start + working_set_size) % max_start
        if rng.random() < 0.88:
            offset = rng.randrange(working_set_size)
            sequence.append(f"RES_{window_start + offset + 1}")
        else:
            sequence.append(f"RES_{rng.randrange(pool_size) + 1}")
    return sequence


def generate_zipfian_workload(
    num_requests: int = 600,
    pool_size: int = 24,
    alpha: float = 1.3,
    *,
    seed: int = 909,
) -> list[str]:
    """Generate a skewed Zipfian resource request sequence."""
    rng = random.Random(seed)
    weights = [1.0 / (rank**alpha) for rank in range(1, pool_size + 1)]
    indices = [f"RES_{rank}" for rank in range(1, pool_size + 1)]
    return rng.choices(indices, weights=weights, k=num_requests)


def generate_large_policy_difference_workload(
    num_requests: int = 10000,
    *,
    seed: int = 4242,
) -> list[str]:
    """Generate a deterministic 3-key (A, B, C) sequence exposing FIFO/LRU/LFU trade-offs.

    Cycles deterministically through 250-request macro-blocks:
    - Phase 1 (0..99): Recency-revisit anchor ('A' interleaved with 'B'/'C' probes).
    - Phase 2 (100..159): Heavy anchor + consecutive pair interference ('A' bursts + 'B','C' pairs).
    - Phase 3 (160..249): Working-set shift to {'B', 'C'} exposing LFU frequency pollution.
    """
    rng = random.Random(seed)
    sequence: list[str] = []
    cycle_len = 250

    for idx in range(num_requests):
        pos = idx % cycle_len

        if pos < 100:
            if pos % 2 == 0:
                key = "A" if rng.random() < 0.90 else ("B" if rng.random() < 0.5 else "C")
            else:
                key = "B" if (pos // 2) % 2 == 0 else "C"
                if rng.random() < 0.10:
                    key = "A"
        elif pos < 160:
            sub = (pos - 100) % 5
            if sub in (0, 1, 2):
                key = "A" if rng.random() < 0.92 else "B"
            elif sub == 3:
                key = "B" if rng.random() < 0.85 else "C"
            else:
                key = "C" if rng.random() < 0.85 else "B"
        else:
            r = rng.random()
            if r < 0.04:
                key = "A"
            elif pos % 2 == 0:
                key = "B" if rng.random() < 0.82 else "C"
            else:
                key = "C" if rng.random() < 0.82 else "B"

        sequence.append(key)

    return sequence


def _measure_sequence(
    sequence: list[str],
    capacity: int,
) -> dict[str, BenchmarkPolicyMetrics]:
    """Run ``sequence`` on fresh FIFO, LRU, and LFU CacheManagers."""
    metrics: dict[str, BenchmarkPolicyMetrics] = {}

    for policy in _POLICIES:
        manager = CacheManager(algorithm=policy, capacity=capacity)
        t_start = perf_counter()
        for key in sequence:
            if manager.get(key, _MISSING) is _MISSING:
                manager.put(key, key)
        elapsed_ms = round(max(0.001, (perf_counter() - t_start) * 1000.0), 3)
        stats = manager.get_stats()
        total = stats["hits"] + stats["misses"]
        hit_rate_pct = round(float(stats["hit_rate"]) * 100.0, 2)
        miss_rate_pct = round((stats["misses"] / total) * 100.0, 2) if total > 0 else 0.0
        metrics[policy] = BenchmarkPolicyMetrics(
            hits=stats["hits"],
            misses=stats["misses"],
            hitRate=hit_rate_pct,
            missRate=miss_rate_pct,
            evictions=stats["evictions"],
            executionTimeMs=elapsed_ms,
        )

    return metrics


class BenchmarkService:
    """Executes reproducible Recency-Biased, Zipfian, and Large Policy Difference benchmarks."""

    def run_benchmarks(
        self,
        *,
        capacity: int = 5,
        request_count: int = 600,
        large_capacity: int = 2,
        large_request_count: int = 10000,
    ) -> BenchmarkResponse:
        """Run all benchmark workloads plus capacity scaling curves."""
        recency_seq = generate_recency_workload(
            num_requests=request_count,
            pool_size=24,
            capacity=capacity,
        )
        zipf_seq = generate_zipfian_workload(
            num_requests=request_count,
            pool_size=24,
            alpha=1.3,
        )
        large_seq = generate_large_policy_difference_workload(
            num_requests=large_request_count,
        )

        recency_metrics = _measure_sequence(recency_seq, capacity)
        zipf_metrics = _measure_sequence(zipf_seq, capacity)
        large_metrics = _measure_sequence(large_seq, large_capacity)

        scaling_requests = min(request_count, 400)
        scaling_points: list[BenchmarkCapacityPoint] = []
        for cap in _SCALING_CAPACITIES:
            r_m = _measure_sequence(
                generate_recency_workload(
                    num_requests=scaling_requests,
                    pool_size=20,
                    capacity=cap,
                ),
                cap,
            )
            z_m = _measure_sequence(
                generate_zipfian_workload(
                    num_requests=scaling_requests,
                    pool_size=20,
                    alpha=1.3,
                ),
                cap,
            )
            scaling_points.append(
                BenchmarkCapacityPoint(
                    capacity=cap,
                    recencyFIFO=r_m["FIFO"].hitRate,
                    recencyLRU=r_m["LRU"].hitRate,
                    recencyLFU=r_m["LFU"].hitRate,
                    zipfFIFO=z_m["FIFO"].hitRate,
                    zipfLRU=z_m["LRU"].hitRate,
                    zipfLFU=z_m["LFU"].hitRate,
                )
            )

        return BenchmarkResponse(
            capacity=capacity,
            requestCount=request_count,
            largeCapacity=large_capacity,
            largeRequestCount=large_request_count,
            source="live-backend",
            workloads={
                "recencyBiased": BenchmarkWorkloadResult(
                    label="Workload A — Recency-Biased (Phase-Shift Study Bursts)",
                    description=(
                        "Students revise a narrow set of units in bursts before shifting to "
                        "the next subject. LRU protects active units while FIFO evicts "
                        "frequently revisited items."
                    ),
                    capacity=capacity,
                    requestCount=request_count,
                    metrics=recency_metrics,
                ),
                "zipfian": BenchmarkWorkloadResult(
                    label="Workload B — Skewed / Zipfian (80/20 Popularity)",
                    description=(
                        "A small set of PYQs and lab manuals receive most requests while "
                        "long-tail notes pass through. LFU retains hot items across cold scans."
                    ),
                    capacity=capacity,
                    requestCount=request_count,
                    metrics=zipf_metrics,
                ),
                "largePolicyDifference": BenchmarkWorkloadResult(
                    label="Workload C — Large Policy Difference Benchmark (3-Key Contention)",
                    description=(
                        "Deterministic 3-regime workload over keys A, B, and C at capacity 2 "
                        "combining recency revisits, hot-anchor bursts, and working-set shifts "
                        "to expose FIFO, LRU, and LFU divergence."
                    ),
                    capacity=large_capacity,
                    requestCount=large_request_count,
                    keys=["A", "B", "C"],
                    metrics=large_metrics,
                ),
            },
            capacityScaling=scaling_points,
        )

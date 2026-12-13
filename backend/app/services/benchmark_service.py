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
        metrics[policy] = BenchmarkPolicyMetrics(
            hits=stats["hits"],
            misses=stats["misses"],
            hitRate=round(float(stats["hit_rate"]) * 100.0, 2),
            evictions=stats["evictions"],
            executionTimeMs=elapsed_ms,
        )

    return metrics


class BenchmarkService:
    """Executes reproducible Recency-Biased vs. Zipfian benchmarks."""

    def run_benchmarks(
        self,
        *,
        capacity: int = 5,
        request_count: int = 600,
    ) -> BenchmarkResponse:
        """Run both benchmark workloads plus capacity scaling curves."""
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

        recency_metrics = _measure_sequence(recency_seq, capacity)
        zipf_metrics = _measure_sequence(zipf_seq, capacity)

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
            source="live-backend",
            workloads={
                "recencyBiased": BenchmarkWorkloadResult(
                    label="Workload A — Recency-Biased (Phase-Shift Study Bursts)",
                    description=(
                        "Students revise a narrow set of units in bursts before shifting to "
                        "the next subject. LRU protects active units while FIFO evicts "
                        "frequently revisited items."
                    ),
                    metrics=recency_metrics,
                ),
                "zipfian": BenchmarkWorkloadResult(
                    label="Workload B — Skewed / Zipfian (80/20 Popularity)",
                    description=(
                        "A small set of PYQs and lab manuals receive most requests while "
                        "long-tail notes pass through. LFU retains hot items across cold scans."
                    ),
                    metrics=zipf_metrics,
                ),
            },
            capacityScaling=scaling_points,
        )

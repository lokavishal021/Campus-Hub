/**
 * Frontend Preview Cache Adapter (used ONLY when FastAPI backend is not connected).
 * Implements genuine FIFO, LRU, and LFU (with LRU tie-breaker) policies so the
 * UI can be interactively demonstrated and tested before/during backend integration.
 */

class FIFOPolicy {
  constructor(capacity) {
    this.capacity = Math.max(1, capacity);
    this.map = new Map();
    this.queue = [];
    this.hits = 0;
    this.misses = 0;
    this.evictions = 0;
    this.stepCounter = 0;
  }

  access(key, meta = {}) {
    const t0 = performance.now();
    this.stepCounter += 1;
    let status = 'MISS';
    let evictedKey = null;

    if (this.map.has(key)) {
      this.hits += 1;
      status = 'HIT';
      const entry = this.map.get(key);
      entry.lastAccessed = new Date().toLocaleTimeString();
    } else {
      this.misses += 1;
      if (this.map.size >= this.capacity) {
        evictedKey = this.queue.shift();
        this.map.delete(evictedKey);
        this.evictions += 1;
      }
      this.queue.push(key);
      this.map.set(key, {
        key,
        title: meta.title || key,
        frequency: 1,
        insertedOrder: this.stepCounter,
        lastAccessed: new Date().toLocaleTimeString(),
      });
    }

    const latencyMs = Number(Math.max(0.01, performance.now() - t0).toFixed(3));
    return { status, evictedKey, latencyMs, snapshot: this.getEntries() };
  }

  getEntries() {
    // Insertion order: oldest at front (next to evict), newest at back
    return this.queue.map((k, idx) => ({
      ...this.map.get(k),
      position: idx + 1,
      nextToEvict: idx === 0 && this.queue.length >= this.capacity,
    }));
  }
}

class LRUPolicy {
  constructor(capacity) {
    this.capacity = Math.max(1, capacity);
    // JS Map maintains insertion order; deleting & re-inserting puts MRU at the end,
    // making the first key the LRU (tail) in O(1).
    this.map = new Map();
    this.hits = 0;
    this.misses = 0;
    this.evictions = 0;
    this.stepCounter = 0;
  }

  access(key, meta = {}) {
    const t0 = performance.now();
    this.stepCounter += 1;
    let status = 'MISS';
    let evictedKey = null;

    if (this.map.has(key)) {
      this.hits += 1;
      status = 'HIT';
      const existing = this.map.get(key);
      this.map.delete(key);
      this.map.set(key, {
        ...existing,
        frequency: existing.frequency + 1,
        lastAccessed: new Date().toLocaleTimeString(),
      });
    } else {
      this.misses += 1;
      if (this.map.size >= this.capacity) {
        evictedKey = this.map.keys().next().value;
        this.map.delete(evictedKey);
        this.evictions += 1;
      }
      this.map.set(key, {
        key,
        title: meta.title || key,
        frequency: 1,
        insertedOrder: this.stepCounter,
        lastAccessed: new Date().toLocaleTimeString(),
      });
    }

    const latencyMs = Number(Math.max(0.01, performance.now() - t0).toFixed(3));
    return { status, evictedKey, latencyMs, snapshot: this.getEntries() };
  }

  getEntries() {
    // Return MRU -> LRU order for UI display
    const arr = Array.from(this.map.values()).reverse();
    return arr.map((entry, idx) => ({
      ...entry,
      recencyRank: idx + 1,
      nextToEvict: idx === arr.length - 1 && arr.length >= this.capacity,
    }));
  }
}

class LFUPolicy {
  constructor(capacity) {
    this.capacity = Math.max(1, capacity);
    this.keyToNode = new Map();
    this.freqBuckets = new Map(); // freq -> Map(key -> node) preserving insertion/recency order
    this.minFreq = 0;
    this.hits = 0;
    this.misses = 0;
    this.evictions = 0;
    this.stepCounter = 0;
  }

  _touch(node) {
    const oldFreq = node.frequency;
    const oldBucket = this.freqBuckets.get(oldFreq);
    oldBucket.delete(node.key);
    if (oldBucket.size === 0) {
      this.freqBuckets.delete(oldFreq);
      if (this.minFreq === oldFreq) {
        this.minFreq += 1;
      }
    }

    const newFreq = oldFreq + 1;
    node.frequency = newFreq;
    node.lastAccessed = new Date().toLocaleTimeString();

    if (!this.freqBuckets.has(newFreq)) {
      this.freqBuckets.set(newFreq, new Map());
    }
    this.freqBuckets.get(newFreq).set(node.key, node);
  }

  access(key, meta = {}) {
    const t0 = performance.now();
    this.stepCounter += 1;
    let status = 'MISS';
    let evictedKey = null;

    if (this.keyToNode.has(key)) {
      this.hits += 1;
      status = 'HIT';
      this._touch(this.keyToNode.get(key));
    } else {
      this.misses += 1;
      if (this.keyToNode.size >= this.capacity) {
        const minBucket = this.freqBuckets.get(this.minFreq);
        // Tie-breaker: LRU inside minimum-frequency bucket (first key in Map)
        evictedKey = minBucket.keys().next().value;
        minBucket.delete(evictedKey);
        if (minBucket.size === 0) {
          this.freqBuckets.delete(this.minFreq);
        }
        this.keyToNode.delete(evictedKey);
        this.evictions += 1;
      }

      const newNode = {
        key,
        title: meta.title || key,
        frequency: 1,
        insertedOrder: this.stepCounter,
        lastAccessed: new Date().toLocaleTimeString(),
      };
      this.keyToNode.set(key, newNode);
      if (!this.freqBuckets.has(1)) {
        this.freqBuckets.set(1, new Map());
      }
      this.freqBuckets.get(1).set(key, newNode);
      this.minFreq = 1;
    }

    const latencyMs = Number(Math.max(0.01, performance.now() - t0).toFixed(3));
    return { status, evictedKey, latencyMs, snapshot: this.getEntries() };
  }

  getEntries() {
    const sorted = Array.from(this.keyToNode.values()).sort((a, b) => b.frequency - a.frequency);
    const minBucket = this.freqBuckets.get(this.minFreq);
    const candidateEvictKey = minBucket ? minBucket.keys().next().value : null;
    return sorted.map((entry, idx) => ({
      ...entry,
      rank: idx + 1,
      nextToEvict: this.keyToNode.size >= this.capacity && entry.key === candidateEvictKey,
    }));
  }
}

export function createPolicyInstance(policy, capacity) {
  switch (policy) {
    case 'FIFO':
      return new FIFOPolicy(capacity);
    case 'LFU':
      return new LFUPolicy(capacity);
    case 'LRU':
    default:
      return new LRUPolicy(capacity);
  }
}

export function simulateComparison(
  sequence,
  capacity,
  resourceLookup = {},
  { includeTrace = true } = {}
) {
  const policies = ['FIFO', 'LRU', 'LFU'];
  const results = {};

  for (const policyName of policies) {
    const engine = createPolicyInstance(policyName, capacity);
    const trace = [];
    const tStart = performance.now();

    sequence.forEach((key, index) => {
      const meta = includeTrace ? resourceLookup[key] || { title: key } : undefined;
      const stepRes = engine.access(key, meta);
      if (includeTrace) {
        trace.push({
          step: index + 1,
          key,
          status: stepRes.status,
          evicted: stepRes.evictedKey,
          state: stepRes.snapshot.map((e) => ({
            key: e.key,
            frequency: e.frequency,
            nextToEvict: e.nextToEvict,
          })),
        });
      }
    });

    const totalTime = Number(Math.max(0.001, performance.now() - tStart).toFixed(3));
    const total = sequence.length || 1;
    results[policyName] = {
      hits: engine.hits,
      misses: engine.misses,
      hitRate: Number(((engine.hits / total) * 100).toFixed(2)),
      missRate: Number(((engine.misses / total) * 100).toFixed(2)),
      evictions: engine.evictions,
      executionTimeMs: totalTime,
      finalEntries: includeTrace ? engine.getEntries() : [],
      trace,
    };
  }

  return {
    capacity,
    totalRequests: sequence.length,
    results,
  };
}

// Deterministic seeded PRNG so benchmark runs are reproducible & honest
function createSeededRng(seed = 42) {
  let s = seed % 2147483647;
  if (s <= 0) s += 2147483646;
  return () => {
    s = (s * 16807) % 2147483647;
    return (s - 1) / 2147483646;
  };
}

export function generateRecencyWorkload(numRequests = 600, poolSize = 24, capacity = 5) {
  const rng = createSeededRng(2026);
  const seq = [];
  const workingSetSize = Math.max(2, Math.min(capacity, 4));
  let windowStart = 0;

  for (let i = 0; i < numRequests; i++) {
    // Every ~45 requests, shift active subject/exam topic window (classic phase-shift recency)
    if (i > 0 && i % 45 === 0) {
      windowStart = (windowStart + workingSetSize) % (poolSize - workingSetSize);
    }
    if (rng() < 0.88) {
      const offset = Math.floor(rng() * workingSetSize);
      seq.push(`RES_${windowStart + offset + 1}`);
    } else {
      seq.push(`RES_${Math.floor(rng() * poolSize) + 1}`);
    }
  }
  return seq;
}

export function generateZipfianWorkload(numRequests = 600, poolSize = 24, alpha = 1.25) {
  const rng = createSeededRng(909);
  const weights = [];
  let sum = 0;
  for (let i = 1; i <= poolSize; i++) {
    const w = 1 / Math.pow(i, alpha);
    weights.push(w);
    sum += w;
  }
  const cdf = [];
  let acc = 0;
  for (const w of weights) {
    acc += w / sum;
    cdf.push(acc);
  }

  const seq = [];
  for (let i = 0; i < numRequests; i++) {
    const r = rng();
    let chosen = poolSize;
    for (let j = 0; j < cdf.length; j++) {
      if (r <= cdf[j]) {
        chosen = j + 1;
        break;
      }
    }
    seq.push(`RES_${chosen}`);
  }
  return seq;
}

export function generateLargePolicyDifferenceWorkload(numRequests = 10000) {
  const rng = createSeededRng(4242);
  const seq = [];
  const cycleLen = 250;

  for (let idx = 0; idx < numRequests; idx++) {
    const pos = idx % cycleLen;
    let key;

    if (pos < 100) {
      if (pos % 2 === 0) {
        key = rng() < 0.90 ? 'A' : rng() < 0.5 ? 'B' : 'C';
      } else {
        key = Math.floor(pos / 2) % 2 === 0 ? 'B' : 'C';
        if (rng() < 0.10) key = 'A';
      }
    } else if (pos < 160) {
      const sub = (pos - 100) % 5;
      if (sub === 0 || sub === 1 || sub === 2) {
        key = rng() < 0.92 ? 'A' : 'B';
      } else if (sub === 3) {
        key = rng() < 0.85 ? 'B' : 'C';
      } else {
        key = rng() < 0.85 ? 'C' : 'B';
      }
    } else {
      const r = rng();
      if (r < 0.04) {
        key = 'A';
      } else if (pos % 2 === 0) {
        key = rng() < 0.82 ? 'B' : 'C';
      } else {
        key = rng() < 0.82 ? 'C' : 'B';
      }
    }

    seq.push(key);
  }

  return seq;
}

export function runPreviewBenchmarks(
  capacity = 5,
  requestCount = 600,
  largeRequestCount = 10000,
  largeCapacity = 2
) {
  const recencySeq = generateRecencyWorkload(requestCount, 24, capacity);
  const zipfSeq = generateZipfianWorkload(requestCount, 24, 1.3);
  const largeSeq = generateLargePolicyDifferenceWorkload(largeRequestCount);

  const recencyCmp = simulateComparison(recencySeq, capacity, {}, { includeTrace: false });
  const zipfCmp = simulateComparison(zipfSeq, capacity, {}, { includeTrace: false });
  const largeCmp = simulateComparison(largeSeq, largeCapacity, {}, { includeTrace: false });

  const capacityScaling = [2, 3, 4, 5, 6, 8, 10].map((cap) => {
    const r = simulateComparison(generateRecencyWorkload(400, 20, cap), cap, {}, { includeTrace: false }).results;
    const z = simulateComparison(generateZipfianWorkload(400, 20, 1.3), cap, {}, { includeTrace: false }).results;
    return {
      capacity: cap,
      recencyFIFO: r.FIFO.hitRate,
      recencyLRU: r.LRU.hitRate,
      recencyLFU: r.LFU.hitRate,
      zipfFIFO: z.FIFO.hitRate,
      zipfLRU: z.LRU.hitRate,
      zipfLFU: z.LFU.hitRate,
    };
  });

  const stripTrace = (res) => {
    const out = {};
    for (const k of Object.keys(res)) {
      const { trace, finalEntries, ...metrics } = res[k];
      out[k] = metrics;
    }
    return out;
  };

  return {
    capacity,
    requestCount,
    largeCapacity,
    largeRequestCount,
    source: 'preview-local-engine',
    workloads: {
      recencyBiased: {
        label: 'Workload A — Recency-Biased (Phase-Shift Study Bursts)',
        description:
          'Students revise a narrow set of units in bursts before shifting to the next subject. LRU protects active units while LFU suffers from stale frequency counts.',
        capacity,
        requestCount,
        metrics: stripTrace(recencyCmp.results),
      },
      zipfian: {
        label: 'Workload B — Skewed / Zipfian (80/20 Popularity)',
        description:
          'A small set of PYQs and lab manuals receive most requests while random notes pass through. LFU retains hot items even across occasional cold scans.',
        capacity,
        requestCount,
        metrics: stripTrace(zipfCmp.results),
      },
      largePolicyDifference: {
        label: 'Workload C — Large Policy Difference Benchmark (3-Key Contention)',
        description:
          'Deterministic 3-regime workload over keys A, B, and C at capacity 2 combining recency revisits, hot-anchor bursts, and working-set shifts.',
        capacity: largeCapacity,
        requestCount: largeRequestCount,
        keys: ['A', 'B', 'C'],
        metrics: stripTrace(largeCmp.results),
      },
    },
    capacityScaling,
  };
}

const MEM_BASE_RUNTIME_MB = 2.0;
const MEM_RECORD_FOOTPRINT_MB = 0.02;
const MEM_CHUNK_SIZE = 250;
const MEM_CHUNK_BUFFER_ENTRY_MB = 0.005;
const MEM_CACHE_SLOT_MB = 0.25;
const MEMORY_LIMIT_ERROR = 'Memory Limit Exceeded — Unable to process workload without optimization.';

export function createDefaultMemoryDemoState() {
  return {
    status: 'IDLE',
    memoryStatus: 'IDLE',
    cacheStatus: 'DISABLED',
    datasetSize: 0,
    keyPoolSize: 0,
    memoryLimitMb: 64.0,
    chunkSize: MEM_CHUNK_SIZE,
    chunksProcessed: 0,
    cacheCapacity: 16,
    selectedPolicy: 'LRU',
    memoryUsageBeforeMb: 0,
    memoryUsageAfterMb: null,
    memorySavedMb: 0,
    memoryReductionPct: 0,
    memoryExceeded: false,
    errorMessage: '',
    activeResult: null,
    policyComparisons: {},
    source: 'preview',
  };
}

function executeChunkedMemoryWorkload(datasetSize, poolSize, cacheCapacity, policyName, optimizedMb) {
  const engine = createPolicyInstance(policyName, cacheCapacity);
  const hotSplit = Math.max(2, Math.floor(poolSize / 4));
  const midSpan = Math.max(2, Math.floor(poolSize / 3));
  const midEnd = Math.min(poolSize, hotSplit + midSpan);
  const labels = Array.from({ length: poolSize }, (_, idx) => `RES_${String(idx + 1).padStart(2, '0')}`);

  let rngState = 7107 >>> 0;
  const nextU32 = () => {
    rngState = (Math.imul(rngState, 1664525) + 1013904223) >>> 0;
    return rngState;
  };

  let chunksProcessed = 0;
  let processedRequests = 0;
  const tStart = performance.now();

  for (let start = 0; start < datasetSize; start += MEM_CHUNK_SIZE) {
    const end = Math.min(datasetSize, start + MEM_CHUNK_SIZE);
    const chunk = [];
    for (let i = start; i < end; i += 1) {
      const pos = i % 200;
      const roll = (nextU32() % 1000) / 1000.0;
      const draw = nextU32();
      let keyIdx;
      if (pos < 80) {
        keyIdx = roll < 0.82 ? draw % hotSplit : draw % poolSize;
      } else if (pos < 140) {
        keyIdx =
          roll < 0.82 && midEnd > hotSplit
            ? hotSplit + (draw % (midEnd - hotSplit))
            : draw % poolSize;
      } else {
        const unit = draw / 4294967296.0;
        keyIdx = Math.min(poolSize - 1, Math.floor(Math.pow(unit, 2.2) * poolSize));
      }
      chunk.push(labels[keyIdx]);
    }
    chunksProcessed += 1;
    for (const key of chunk) {
      engine.access(key, { title: key });
      processedRequests += 1;
    }
  }

  const elapsedMs = Number(Math.max(0.01, performance.now() - tStart).toFixed(2));
  const total = engine.hits + engine.misses;
  const hitRate = total > 0 ? Number(((engine.hits / total) * 100.0).toFixed(2)) : 0.0;

  return {
    policy: policyName,
    cacheCapacity,
    hits: engine.hits,
    misses: engine.misses,
    evictions: engine.evictions,
    hitRate,
    processedRequests,
    chunksProcessed,
    memoryUsageAfterMb: optimizedMb,
    executionTimeMs: elapsedMs,
    retainedKeys: engine.getEntries().map((e) => e.key),
  };
}

export function injectPreviewMemoryWorkload({
  datasetSize = 10000,
  memoryLimitMb = 64.0,
  cacheCapacity = 16,
  policy = 'LRU',
} = {}) {
  const safeSize = Math.min(50000, Math.max(100, Number(datasetSize) || 10000));
  const safeLimit = Math.min(2048, Math.max(4, Number(memoryLimitMb) || 64));
  const safeCapacity = Math.min(128, Math.max(2, Number(cacheCapacity) || 16));
  const normalizedPolicy = ['FIFO', 'LRU', 'LFU'].includes(String(policy).toUpperCase())
    ? String(policy).toUpperCase()
    : 'LRU';
  const poolSize = Math.max(safeCapacity * 2, 16);
  const beforeMb = Number((MEM_BASE_RUNTIME_MB + safeSize * MEM_RECORD_FOOTPRINT_MB).toFixed(2));
  const exceeded = beforeMb > safeLimit;

  return {
    status: exceeded ? 'PRESSURE_DETECTED' : 'WITHIN_LIMIT',
    memoryStatus: exceeded ? 'EXCEEDED' : 'WITHIN_LIMIT',
    cacheStatus: 'DISABLED',
    datasetSize: safeSize,
    keyPoolSize: poolSize,
    memoryLimitMb: Number(safeLimit.toFixed(2)),
    chunkSize: MEM_CHUNK_SIZE,
    chunksProcessed: 0,
    cacheCapacity: safeCapacity,
    selectedPolicy: normalizedPolicy,
    memoryUsageBeforeMb: beforeMb,
    memoryUsageAfterMb: null,
    memorySavedMb: 0,
    memoryReductionPct: 0,
    memoryExceeded: exceeded,
    errorMessage: exceeded ? MEMORY_LIMIT_ERROR : '',
    activeResult: null,
    policyComparisons: {},
    source: 'preview',
  };
}

export function optimizePreviewMemoryWorkload(currentDemo, {
  action = 'optimize_policy',
  policy = null,
  cacheCapacity = null,
} = {}) {
  if (!currentDemo || currentDemo.datasetSize <= 0) {
    throw new Error('Inject a large dataset before running cache optimization.');
  }

  const targetPolicy =
    policy && ['FIFO', 'LRU', 'LFU'].includes(String(policy).toUpperCase())
      ? String(policy).toUpperCase()
      : currentDemo.selectedPolicy;
  const targetCapacity =
    cacheCapacity !== null && cacheCapacity !== undefined
      ? Math.min(128, Math.max(2, Number(cacheCapacity) || currentDemo.cacheCapacity))
      : currentDemo.cacheCapacity;
  const poolSize = Math.max(targetCapacity * 2, 16);
  const activeChunkLen = Math.min(currentDemo.datasetSize, MEM_CHUNK_SIZE);
  const optimizedMb = Number(
    (
      MEM_BASE_RUNTIME_MB +
      activeChunkLen * MEM_CHUNK_BUFFER_ENTRY_MB +
      targetCapacity * MEM_CACHE_SLOT_MB
    ).toFixed(2)
  );

  const existingComparisons =
    targetCapacity === currentDemo.cacheCapacity && poolSize === currentDemo.keyPoolSize
      ? { ...(currentDemo.policyComparisons || {}) }
      : {};

  if (optimizedMb > currentDemo.memoryLimitMb) {
    return {
      ...currentDemo,
      status: 'OPTIMIZATION_FAILED',
      memoryStatus: 'EXCEEDED',
      cacheStatus: action === 'enable_cache' ? 'ENABLED' : 'OPTIMIZED',
      keyPoolSize: poolSize,
      cacheCapacity: targetCapacity,
      selectedPolicy: targetPolicy,
      chunksProcessed: 0,
      memoryUsageAfterMb: optimizedMb,
      memorySavedMb: 0,
      memoryReductionPct: 0,
      memoryExceeded: true,
      errorMessage: `${MEMORY_LIMIT_ERROR} Bounded cache footprint (${optimizedMb.toFixed(2)} MB) still exceeds configured limit (${currentDemo.memoryLimitMb.toFixed(2)} MB).`,
      activeResult: null,
      policyComparisons: {},
      source: 'preview',
    };
  }

  const policiesToRun = action === 'compare_all' ? ['FIFO', 'LRU', 'LFU'] : [targetPolicy];
  for (const pol of policiesToRun) {
    existingComparisons[pol] = executeChunkedMemoryWorkload(
      currentDemo.datasetSize,
      poolSize,
      targetCapacity,
      pol,
      optimizedMb
    );
  }

  const activeOutcome = existingComparisons[targetPolicy];
  const beforeMb = currentDemo.memoryUsageBeforeMb;
  const savedMb = Number(Math.max(0, beforeMb - optimizedMb).toFixed(2));
  const reductionPct =
    beforeMb > 0 ? Number(Math.max(0, ((beforeMb - optimizedMb) / beforeMb) * 100.0).toFixed(1)) : 0;

  return {
    status: action === 'enable_cache' ? 'CACHE_ENABLED' : 'OPTIMIZED',
    memoryStatus: 'OPTIMIZED',
    cacheStatus: action === 'enable_cache' ? 'ENABLED' : 'OPTIMIZED',
    datasetSize: currentDemo.datasetSize,
    keyPoolSize: poolSize,
    memoryLimitMb: currentDemo.memoryLimitMb,
    chunkSize: MEM_CHUNK_SIZE,
    chunksProcessed: Math.ceil(currentDemo.datasetSize / MEM_CHUNK_SIZE),
    cacheCapacity: targetCapacity,
    selectedPolicy: targetPolicy,
    memoryUsageBeforeMb: beforeMb,
    memoryUsageAfterMb: optimizedMb,
    memorySavedMb: savedMb,
    memoryReductionPct: reductionPct,
    memoryExceeded: false,
    errorMessage: '',
    activeResult: activeOutcome,
    policyComparisons: existingComparisons,
    source: 'preview',
  };
}

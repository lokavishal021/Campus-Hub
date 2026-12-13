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

export function simulateComparison(sequence, capacity, resourceLookup = {}) {
  const policies = ['FIFO', 'LRU', 'LFU'];
  const results = {};

  for (const policyName of policies) {
    const engine = createPolicyInstance(policyName, capacity);
    const trace = [];
    const tStart = performance.now();

    sequence.forEach((key, index) => {
      const meta = resourceLookup[key] || { title: key };
      const stepRes = engine.access(key, meta);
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
    });

    const totalTime = Number((performance.now() - tStart).toFixed(3));
    const total = sequence.length || 1;
    results[policyName] = {
      hits: engine.hits,
      misses: engine.misses,
      hitRate: Number(((engine.hits / total) * 100).toFixed(2)),
      evictions: engine.evictions,
      executionTimeMs: totalTime,
      finalEntries: engine.getEntries(),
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

export function runPreviewBenchmarks(capacity = 5, requestCount = 600) {
  const recencySeq = generateRecencyWorkload(requestCount, 24, capacity);
  const zipfSeq = generateZipfianWorkload(requestCount, 24, 1.3);

  const recencyCmp = simulateComparison(recencySeq, capacity);
  const zipfCmp = simulateComparison(zipfSeq, capacity);

  const capacityScaling = [2, 3, 4, 5, 6, 8, 10].map((cap) => {
    const r = simulateComparison(generateRecencyWorkload(400, 20, cap), cap).results;
    const z = simulateComparison(generateZipfianWorkload(400, 20, 1.3), cap).results;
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
    source: 'preview-local-engine',
    workloads: {
      recencyBiased: {
        label: 'Workload A — Recency-Biased (Phase-Shift Study Bursts)',
        description:
          'Students revise a narrow set of units in bursts before shifting to the next subject. LRU protects active units while LFU suffers from stale frequency counts.',
        metrics: stripTrace(recencyCmp.results),
      },
      zipfian: {
        label: 'Workload B — Skewed / Zipfian (80/20 Popularity)',
        description:
          'A small set of PYQs and lab manuals receive most requests while random notes pass through. LFU retains hot items even across occasional cold scans.',
        metrics: stripTrace(zipfCmp.results),
      },
    },
    capacityScaling,
  };
}

import {
  INITIAL_RESOURCES,
  TIMETABLE_DATA,
  ANNOUNCEMENTS_DATA,
} from '../data/mockData';
import {
  createPolicyInstance,
  simulateComparison,
  runPreviewBenchmarks,
  createDefaultMemoryDemoState,
  injectPreviewMemoryWorkload,
  optimizePreviewMemoryWorkload,
} from './previewCacheAdapter';

function resolveDefaultApiBase() {
  if (import.meta.env.VITE_API_BASE_URL) {
    return import.meta.env.VITE_API_BASE_URL;
  }
  if (typeof window !== 'undefined' && !['5173', '3000'].includes(window.location.port)) {
    return window.location.origin;
  }
  return 'http://localhost:8000';
}

const DEFAULT_API_BASE = resolveDefaultApiBase();
const CACHE_POLICIES = ['FIFO', 'LRU', 'LFU'];

class CampusHubApiClient {
  constructor() {
    this.baseUrl = localStorage.getItem('campushub_api_url') || DEFAULT_API_BASE;
    // 'preview' | 'live'
    this.mode = localStorage.getItem('campushub_backend_mode') || 'preview';

    // Local preview state (used strictly in Preview Mode)
    this.previewResources = [...INITIAL_RESOURCES];
    this.previewPolicy = 'LRU';
    this.previewStates = {
      FIFO: this._createPreviewState('FIFO', 4),
      LRU: this._createPreviewState('LRU', 4),
      LFU: this._createPreviewState('LFU', 4),
    };
    this.previewComparedSequence = [];
    this.previewMemoryDemo = createDefaultMemoryDemoState();

    // Seed initial realistic preview cache accesses in LRU so Cache Intelligence has initial state
    ['CN_UNIT1', 'AI_UNIT1', 'OS_PYQ25', 'CN_UNIT1', 'JAVA_LAB'].forEach((k) => {
      this._previewAccess(k);
    });
  }

  _createPreviewState(policy, capacity = 4) {
    const safeCapacity = Math.max(1, Number(capacity) || 4);
    return {
      policy,
      capacity: safeCapacity,
      engine: createPolicyInstance(policy, safeCapacity),
      logs: [],
      stepCounter: 0,
      sequence: [],
    };
  }

  setConfig({ baseUrl, mode }) {
    if (baseUrl !== undefined) {
      this.baseUrl = baseUrl.replace(/\/+$/, '');
      localStorage.setItem('campushub_api_url', this.baseUrl);
    }
    if (mode !== undefined) {
      this.mode = mode;
      localStorage.setItem('campushub_backend_mode', this.mode);
    }
  }

  getConfig() {
    return { baseUrl: this.baseUrl, mode: this.mode };
  }

  async checkBackendHealth() {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 2500);
    try {
      const res = await fetch(`${this.baseUrl}/api/cache/stats`, {
        signal: controller.signal,
      });
      clearTimeout(timer);
      return res.ok;
    } catch {
      clearTimeout(timer);
      return false;
    }
  }

  async _fetchJson(path, options = {}) {
    const res = await fetch(`${this.baseUrl}${path}`, {
      headers: options.body instanceof FormData ? undefined : { 'Content-Type': 'application/json' },
      ...options,
    });
    if (!res.ok) {
      const errText = await res.text().catch(() => res.statusText);
      let detail = errText;
      try {
        const parsed = JSON.parse(errText);
        if (parsed && typeof parsed.detail === 'string') {
          detail = parsed.detail;
        }
      } catch {
        // Keep plain text fallback
      }
      throw new Error(`API ${res.status}: ${detail}`);
    }
    return res.json();
  }

  _resourceMapByKey() {
    const map = {};
    for (const r of this.previewResources) {
      map[r.cacheKey] = r;
      map[r.id] = r;
    }
    return map;
  }

  _previewAccess(keyOrId, policyOverride = null, incrementResourceCount = true) {
    const targetPolicy = policyOverride || this.previewPolicy;
    const state = this.previewStates[targetPolicy];
    const map = this._resourceMapByKey();
    const resObj = map[keyOrId];
    const cacheKey = resObj ? resObj.cacheKey : keyOrId;
    const result = state.engine.access(cacheKey, {
      title: resObj ? resObj.title : cacheKey,
    });

    if (resObj && incrementResourceCount) {
      resObj.accessCount = (resObj.accessCount || 0) + 1;
    }

    state.stepCounter += 1;
    state.sequence.push(cacheKey);
    const logItem = {
      step: state.stepCounter,
      key: cacheKey,
      title: resObj ? resObj.title : cacheKey,
      status: result.status,
      evictedKey: result.evictedKey,
      policy: targetPolicy,
      latencyMs: result.latencyMs,
      timestamp: new Date().toLocaleTimeString(),
    };
    state.logs = [logItem, ...state.logs].slice(0, 40);

    return {
      resource: resObj || null,
      cacheEvent: logItem,
    };
  }

  _buildPreviewStats(policy = this.previewPolicy) {
    const state = this.previewStates[policy];
    const total = state.engine.hits + state.engine.misses;
    const hitRate = total > 0 ? Number(((state.engine.hits / total) * 100).toFixed(1)) : 0;
    const avgLatencyMs =
      state.logs.length > 0
        ? Number(
            (
              state.logs.reduce((acc, l) => acc + l.latencyMs, 0) / state.logs.length
            ).toFixed(3)
          )
        : 0;

    return {
      policy: state.policy,
      capacity: state.capacity,
      hits: state.engine.hits,
      misses: state.engine.misses,
      hitRate,
      evictions: state.engine.evictions,
      avgLatencyMs,
      entries: state.engine.getEntries(),
      recentLogs: state.logs,
      sequence: [...state.sequence],
      hasExecuted: total > 0,
      source: 'preview',
    };
  }

  _buildAllPreviewStats() {
    const activeState = this.previewStates[this.previewPolicy];
    return {
      activePolicy: this.previewPolicy,
      capacity: activeState.capacity,
      policies: {
        FIFO: this._buildPreviewStats('FIFO'),
        LRU: this._buildPreviewStats('LRU'),
        LFU: this._buildPreviewStats('LFU'),
      },
      comparedSequence: [...this.previewComparedSequence],
      source: 'preview',
    };
  }

  async getResources(filters = {}) {
    if (this.mode === 'live') {
      const params = new URLSearchParams();
      Object.entries(filters).forEach(([k, v]) => {
        if (v && v !== 'All') params.set(k, v);
      });
      return this._fetchJson(`/api/resources?${params.toString()}`);
    }

    let list = [...this.previewResources];
    if (filters.subject && filters.subject !== 'All') {
      list = list.filter((r) => r.subject === filters.subject);
    }
    if (filters.semester && filters.semester !== 'All') {
      list = list.filter((r) => r.semester === filters.semester);
    }
    if (filters.unit && filters.unit !== 'All') {
      list = list.filter((r) => r.unit === filters.unit);
    }
    if (filters.type && filters.type !== 'All') {
      list = list.filter((r) => r.type === filters.type);
    }
    if (filters.search) {
      const q = filters.search.toLowerCase();
      list = list.filter(
        (r) =>
          r.title.toLowerCase().includes(q) ||
          r.subject.toLowerCase().includes(q) ||
          r.subjectCode.toLowerCase().includes(q) ||
          r.cacheKey.toLowerCase().includes(q) ||
          (r.tags || []).some((t) => t.toLowerCase().includes(q))
      );
    }
    if (filters.sort === 'title') {
      list.sort((a, b) => a.title.localeCompare(b.title));
    } else if (filters.sort === 'popular') {
      list.sort((a, b) => (b.accessCount || 0) - (a.accessCount || 0));
    } else {
      list.sort((a, b) => (b.uploadedAt || '').localeCompare(a.uploadedAt || ''));
    }

    return { resources: list };
  }

  async accessResource(idOrKey) {
    if (this.mode === 'live') {
      return this._fetchJson(`/api/resources/${encodeURIComponent(idOrKey)}`);
    }
    return this._previewAccess(idOrKey);
  }

  async uploadResource(formData) {
    if (this.mode === 'live') {
      return this._fetchJson('/api/resources', {
        method: 'POST',
        body: formData,
      });
    }

    const file = formData.get('file');
    const title = formData.get('title');
    const subject = formData.get('subject');
    const subjectCode = formData.get('subjectCode') || 'CS499';
    const semester = formData.get('semester');
    const unit = formData.get('unit');
    const type = formData.get('type');
    const author = formData.get('author') || 'Student Contributor';
    const description = formData.get('description') || 'Uploaded academic study material.';
    const rawTags = formData.get('tags');
    let tags = [];
    try {
      tags = rawTags ? JSON.parse(rawTags) : [];
    } catch {
      tags = [];
    }

    const cleanSlug = (title || 'DOC')
      .toUpperCase()
      .replace(/[^A-Z0-9]+/g, '_')
      .slice(0, 10)
      .replace(/^_|_$/g, '');

    const id = `RES_${Date.now().toString(36).toUpperCase()}`;
    const cacheKey = `${subjectCode}_${cleanSlug || 'DOC'}`;
    const fileUrl = file ? URL.createObjectURL(file) : null;
    const sizeMb = file ? `${Math.max(0.1, file.size / (1024 * 1024)).toFixed(2)} MB` : '1.2 MB';
    const rawExt = file?.name?.includes('.') ? `.${file.name.split('.').pop().toLowerCase()}` : '.pdf';

    const newResource = {
      id,
      cacheKey,
      title,
      subject,
      subjectCode,
      semester,
      unit,
      type,
      fileType: rawExt.replace('.', '').toUpperCase() || 'PDF',
      fileExtension: rawExt,
      mimeType: file?.type || '',
      fileName: file?.name || `${cacheKey}.pdf`,
      fileSize: sizeMb,
      pages: Math.floor(12 + Math.random() * 28),
      author,
      uploadedAt: new Date().toISOString().slice(0, 10),
      accessCount: 0,
      tags: tags.length ? tags : [subjectCode, unit, type],
      accent: 'indigo',
      description,
      fileUrl,
      previewHighlights: [
        `Uploaded file: ${file?.name || 'document.pdf'} (${sizeMb})`,
        `Assigned cache key: ${cacheKey}`,
        `Indexed under ${subject} (${semester} · ${unit})`,
      ],
    };

    this.previewResources = [newResource, ...this.previewResources];
    return { resource: newResource };
  }

  async updateResource(idOrKey, formData) {
    if (this.mode === 'live') {
      return this._fetchJson(`/api/resources/${encodeURIComponent(idOrKey)}`, {
        method: 'PUT',
        body: formData,
      });
    }

    const idx = this.previewResources.findIndex(
      (r) => r.id === idOrKey || r.cacheKey === idOrKey
    );
    if (idx === -1) {
      throw new Error('API 404: Resource not found.');
    }

    const existing = this.previewResources[idx];
    const file = formData.get('file');
    const rawTags = formData.get('tags');
    let tags = existing.tags || [];
    if (rawTags !== null) {
      try {
        const parsed = JSON.parse(rawTags);
        if (Array.isArray(parsed)) tags = parsed;
      } catch {
        tags = String(rawTags)
          .split(',')
          .map((t) => t.trim())
          .filter(Boolean);
      }
    }

    const hasNewFile = file instanceof File && file.name;
    const nextExt = hasNewFile && file.name.includes('.')
      ? `.${file.name.split('.').pop().toLowerCase()}`
      : existing.fileExtension;
    const updated = {
      ...existing,
      title: formData.get('title') ?? existing.title,
      subject: formData.get('subject') ?? existing.subject,
      subjectCode: formData.get('subjectCode') ?? existing.subjectCode,
      semester: formData.get('semester') ?? existing.semester,
      unit: formData.get('unit') ?? existing.unit,
      type: formData.get('type') ?? existing.type,
      author: formData.get('author') || 'Student Contributor',
      description: formData.get('description') ?? existing.description,
      tags,
      ...(hasNewFile
        ? {
            fileType: nextExt ? nextExt.replace('.', '').toUpperCase() : 'PDF',
            fileExtension: nextExt,
            mimeType: file.type || '',
            fileName: file.name,
            fileSize: `${Math.max(0.1, file.size / (1024 * 1024)).toFixed(2)} MB`,
            fileUrl: URL.createObjectURL(file),
          }
        : {}),
    };

    this.previewResources[idx] = updated;
    return { resource: updated };
  }

  async deleteResource(idOrKey) {
    if (this.mode === 'live') {
      return this._fetchJson(`/api/resources/${encodeURIComponent(idOrKey)}`, {
        method: 'DELETE',
      });
    }

    const idx = this.previewResources.findIndex(
      (r) => r.id === idOrKey || r.cacheKey === idOrKey
    );
    if (idx === -1) {
      throw new Error('API 404: Resource not found.');
    }
    const [removed] = this.previewResources.splice(idx, 1);
    return {
      deleted: true,
      id: removed.id,
      cacheKey: removed.cacheKey,
      message: 'Resource deleted successfully.',
    };
  }

  async getTimetable() {
    if (this.mode === 'live') {
      return this._fetchJson('/api/timetable');
    }
    return { classes: TIMETABLE_DATA };
  }

  async getAnnouncements() {
    if (this.mode === 'live') {
      return this._fetchJson('/api/announcements');
    }
    return { announcements: ANNOUNCEMENTS_DATA };
  }

  async getCacheStats() {
    if (this.mode === 'live') {
      return this._fetchJson('/api/cache/stats');
    }
    return this._buildPreviewStats(this.previewPolicy);
  }

  async getAllCacheStats() {
    if (this.mode === 'live') {
      return this._fetchJson('/api/cache/all-stats');
    }
    return this._buildAllPreviewStats();
  }

  async setCachePolicy(policy, capacity) {
    if (this.mode === 'live') {
      const payload = { policy };
      if (capacity !== undefined && capacity !== null) {
        payload.capacity = capacity;
      }
      return this._fetchJson('/api/cache/policy', {
        method: 'POST',
        body: JSON.stringify(payload),
      });
    }
    const normalized = String(policy || 'LRU').toUpperCase();
    const targetState = this.previewStates[normalized] || this._createPreviewState(normalized, 4);
    if (capacity !== undefined && capacity !== null) {
      const nextCap = Math.max(1, Number(capacity) || 4);
      if (nextCap !== targetState.capacity) {
        this.previewStates[normalized] = this._createPreviewState(normalized, nextCap);
      }
    }
    this.previewPolicy = normalized;
    return this._buildPreviewStats(normalized);
  }

  async resetCache(capacity) {
    if (this.mode === 'live') {
      return this._fetchJson('/api/cache/reset', {
        method: 'POST',
        body: JSON.stringify({ capacity }),
      });
    }
    const targetCap = capacity
      ? Math.max(1, Number(capacity))
      : this.previewStates[this.previewPolicy].capacity;
    this.previewStates[this.previewPolicy] = this._createPreviewState(this.previewPolicy, targetCap);
    return this._buildPreviewStats(this.previewPolicy);
  }

  async resetAllCaches(capacity) {
    if (this.mode === 'live') {
      return this._fetchJson('/api/cache/reset-all', {
        method: 'POST',
        body: JSON.stringify({ capacity }),
      });
    }
    const targetCap = capacity
      ? Math.max(1, Number(capacity))
      : this.previewStates[this.previewPolicy].capacity;
    for (const pol of CACHE_POLICIES) {
      this.previewStates[pol] = this._createPreviewState(pol, targetCap);
    }
    this.previewComparedSequence = [];
    this.previewMemoryDemo = createDefaultMemoryDemoState();
    return this._buildAllPreviewStats();
  }

  async compareAllPolicies(sequence, capacity) {
    if (this.mode === 'live') {
      return this._fetchJson('/api/cache/compare', {
        method: 'POST',
        body: JSON.stringify({ capacity, sequence }),
      });
    }
    const targetCap = Math.max(1, Number(capacity) || this.previewStates[this.previewPolicy].capacity);
    const map = this._resourceMapByKey();
    const canonicalSequence = (sequence || [])
      .map((item) => String(item || '').trim())
      .filter(Boolean)
      .map((item) => (map[item] ? map[item].cacheKey : item));

    this.previewComparedSequence = [...canonicalSequence];
    for (const pol of CACHE_POLICIES) {
      this.previewStates[pol] = this._createPreviewState(pol, targetCap);
      for (const key of canonicalSequence) {
        this._previewAccess(key, pol, false);
      }
    }
    return this._buildAllPreviewStats();
  }

  async simulateSequence(sequence, capacity) {
    if (this.mode === 'live') {
      return this._fetchJson('/api/cache/simulate', {
        method: 'POST',
        body: JSON.stringify({
          capacity,
          sequence,
          policies: ['FIFO', 'LRU', 'LFU'],
        }),
      });
    }
    return simulateComparison(sequence, capacity, this._resourceMapByKey());
  }

  async runBenchmarks(
    capacity = 5,
    requestCount = 600,
    largeRequestCount = 10000,
    largeCapacity = 2
  ) {
    if (this.mode === 'live') {
      return this._fetchJson('/api/benchmarks/run', {
        method: 'POST',
        body: JSON.stringify({
          capacity,
          requestCount,
          largeRequestCount,
          largeCapacity,
        }),
      });
    }
    return runPreviewBenchmarks(capacity, requestCount, largeRequestCount, largeCapacity);
  }

  async getMemoryPressureState() {
    if (this.mode === 'live') {
      return this._fetchJson('/api/cache/memory-pressure');
    }
    return { ...this.previewMemoryDemo };
  }

  async injectMemoryWorkload({ datasetSize, memoryLimitMb, cacheCapacity, policy }) {
    if (this.mode === 'live') {
      return this._fetchJson('/api/cache/memory-pressure/inject', {
        method: 'POST',
        body: JSON.stringify({
          datasetSize,
          memoryLimitMb,
          cacheCapacity,
          policy,
        }),
      });
    }
    this.previewMemoryDemo = injectPreviewMemoryWorkload({
      datasetSize,
      memoryLimitMb,
      cacheCapacity,
      policy,
    });
    return { ...this.previewMemoryDemo };
  }

  async optimizeMemoryWorkload({ action, policy, cacheCapacity }) {
    if (this.mode === 'live') {
      return this._fetchJson('/api/cache/memory-pressure/optimize', {
        method: 'POST',
        body: JSON.stringify({
          action,
          policy,
          cacheCapacity,
        }),
      });
    }
    this.previewMemoryDemo = optimizePreviewMemoryWorkload(this.previewMemoryDemo, {
      action,
      policy,
      cacheCapacity,
    });
    return { ...this.previewMemoryDemo };
  }

  async resetMemoryDemo() {
    if (this.mode === 'live') {
      return this._fetchJson('/api/cache/memory-pressure/reset', {
        method: 'POST',
      });
    }
    this.previewMemoryDemo = createDefaultMemoryDemoState();
    return { ...this.previewMemoryDemo };
  }
}

export const api = new CampusHubApiClient();

import { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Cpu,
  RotateCcw,
  Zap,
  Database,
  Trash2,
  MousePointerClick,
  Layers,
  Info,
} from 'lucide-react';

const POLICY_META = {
  FIFO: {
    name: 'FIFO (Naive Baseline)',
    structure: 'HashMap + Queue',
    complexity: 'O(1) time · O(n) space',
    rule: 'Evicts the oldest inserted resource regardless of recent or frequent usage.',
    color: 'amber',
  },
  LRU: {
    name: 'LRU (Least Recently Used)',
    structure: 'HashMap + Doubly Linked List',
    complexity: 'O(1) time · O(n) space',
    rule: 'Moves accessed items to MRU head; evicts the least recently used tail item.',
    color: 'indigo',
  },
  LFU: {
    name: 'LFU (Least Frequently Used)',
    structure: 'HashMap + Frequency Buckets',
    complexity: 'O(1) amortized · O(n) space',
    rule: 'Tracks frequency in buckets; evicts lowest-frequency item (LRU tie-breaker).',
    color: 'emerald',
  },
};

export default function CacheIntelligencePage({
  resources,
  cacheStats,
  onChangePolicy,
  onResetCache,
  onTriggerAccess,
  backendMode,
}) {
  const [capacityInput, setCapacityInput] = useState(cacheStats?.capacity || 4);
  const [busyKey, setBusyKey] = useState(null);

  const activePolicy = cacheStats?.policy || 'LRU';
  const meta = POLICY_META[activePolicy];
  const entries = cacheStats?.entries || [];
  const logs = cacheStats?.recentLogs || [];

  const handlePolicySelect = async (policy) => {
    await onChangePolicy(policy, capacityInput);
  };

  const handleCapacityChange = async (nextCap) => {
    setCapacityInput(nextCap);
    await onChangePolicy(activePolicy, nextCap);
  };

  const handleAccessClick = async (res) => {
    setBusyKey(res.cacheKey);
    await onTriggerAccess(res);
    setBusyKey(null);
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="px-2.5 py-0.5 rounded-full bg-indigo-100 text-indigo-700 text-[11px] font-bold uppercase tracking-wider">
              CachePolicyAnalyzer · Live Engine
            </span>
            {backendMode === 'preview' && (
              <span className="px-2.5 py-0.5 rounded-full bg-amber-100 text-amber-800 text-[11px] font-semibold">
                Preview Mode (Local JS Adapter)
              </span>
            )}
          </div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight">
            Cache Intelligence Dashboard
          </h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Switch policies, adjust capacity, click academic resources, and watch real-time HIT/MISS &amp; eviction behavior.
          </p>
        </div>

        <button
          onClick={() => onResetCache(capacityInput)}
          className="self-start lg:self-auto px-4 py-2 rounded-xl bg-white border border-slate-200 hover:bg-slate-50 text-slate-700 text-xs font-semibold flex items-center gap-2 shadow-xs cursor-pointer"
        >
          <RotateCcw className="w-3.5 h-3.5" />
          Reset Cache &amp; Counters
        </button>
      </div>

      {/* Controls Bar: Policy Switcher + Capacity Slider */}
      <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs space-y-5">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-5">
          {/* Animated Policy Switcher */}
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
              Eviction Policy
            </label>
            <div className="inline-flex p-1 rounded-xl bg-slate-100 border border-slate-200">
              {['FIFO', 'LRU', 'LFU'].map((pol) => {
                const selected = activePolicy === pol;
                return (
                  <button
                    key={pol}
                    onClick={() => handlePolicySelect(pol)}
                    className={`relative px-5 py-2 rounded-lg text-xs font-bold font-mono transition-colors cursor-pointer ${
                      selected ? 'text-white' : 'text-slate-600 hover:text-slate-900'
                    }`}
                  >
                    {selected && (
                      <motion.div
                        layoutId="cachePolicySwitch"
                        transition={{ type: 'spring', stiffness: 420, damping: 32 }}
                        className="absolute inset-0 bg-slate-900 rounded-lg shadow-xs"
                      />
                    )}
                    <span className="relative z-10">{pol}</span>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Capacity Selector */}
          <div className="flex-1 max-w-sm">
            <div className="flex items-center justify-between mb-2">
              <label className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Cache Capacity (Max Slots)
              </label>
              <span className="px-2.5 py-0.5 rounded-md bg-indigo-50 text-indigo-700 font-mono text-xs font-bold">
                {capacityInput} slots
              </span>
            </div>
            <input
              type="range"
              min={2}
              max={8}
              value={capacityInput}
              onChange={(e) => handleCapacityChange(Number(e.target.value))}
              className="w-full accent-indigo-600 cursor-pointer"
            />
            <div className="flex justify-between text-[10px] font-mono text-slate-400 mt-1">
              <span>2</span>
              <span>3</span>
              <span>4</span>
              <span>5</span>
              <span>6</span>
              <span>7</span>
              <span>8</span>
            </div>
          </div>
        </div>

        {/* Selected Policy Architecture Callout */}
        <div className="rounded-xl bg-slate-50 border border-slate-200/80 p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs">
          <div className="flex items-start sm:items-center gap-2.5">
            <Info className="w-4 h-4 text-indigo-600 shrink-0 mt-0.5 sm:mt-0" />
            <div>
              <span className="font-bold text-slate-900">{meta.name}:</span>{' '}
              <span className="text-slate-600">{meta.rule}</span>
            </div>
          </div>
          <div className="font-mono text-[11px] text-indigo-700 font-semibold shrink-0 bg-indigo-50 px-2.5 py-1 rounded-lg border border-indigo-100">
            {meta.structure} · {meta.complexity}
          </div>
        </div>
      </div>

      {/* Live Metrics Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-xs">
          <div className="text-xs font-semibold text-slate-500">Cache Hits</div>
          <div className="text-2xl font-bold text-emerald-600 font-mono mt-1">
            {cacheStats?.hits ?? 0}
          </div>
        </div>
        <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-xs">
          <div className="text-xs font-semibold text-slate-500">Cache Misses</div>
          <div className="text-2xl font-bold text-amber-600 font-mono mt-1">
            {cacheStats?.misses ?? 0}
          </div>
        </div>
        <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-xs">
          <div className="text-xs font-semibold text-slate-500">Hit Rate</div>
          <div className="text-2xl font-bold text-indigo-600 font-mono mt-1">
            {cacheStats?.hitRate ?? 0}%
          </div>
        </div>
        <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-xs">
          <div className="text-xs font-semibold text-slate-500">Total Evictions</div>
          <div className="text-2xl font-bold text-rose-600 font-mono mt-1">
            {cacheStats?.evictions ?? 0}
          </div>
        </div>
      </div>

      {/* Resource Access Generator */}
      <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs">
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center gap-2">
            <MousePointerClick className="w-4 h-4 text-indigo-600" />
            <h2 className="font-bold text-slate-900 text-sm">
              Generate Live Resource Access Requests
            </h2>
          </div>
          <span className="text-xs text-slate-400">
            Click any resource repeatedly to watch hits, frequencies &amp; evictions
          </span>
        </div>

        <div className="flex flex-wrap gap-2">
          {resources.map((res) => {
            const inCache = entries.some((e) => e.key === res.cacheKey);
            return (
              <motion.button
                key={res.id}
                whileTap={{ scale: 0.96 }}
                onClick={() => handleAccessClick(res)}
                disabled={busyKey === res.cacheKey}
                className={`px-3 py-2 rounded-xl border text-xs font-medium flex items-center gap-2 transition-all cursor-pointer ${
                  inCache
                    ? 'bg-emerald-50/80 border-emerald-300 text-emerald-900 hover:bg-emerald-100'
                    : 'bg-slate-50 border-slate-200 text-slate-700 hover:border-indigo-300 hover:bg-indigo-50/50'
                }`}
              >
                <span
                  className={`w-2 h-2 rounded-full ${
                    inCache ? 'bg-emerald-500' : 'bg-slate-300'
                  }`}
                />
                <span className="font-mono font-bold">{res.cacheKey}</span>
                <span className="text-slate-400 hidden sm:inline">({res.subjectCode})</span>
              </motion.button>
            );
          })}
        </div>
      </div>

      {/* Main Split: Animated Cache Slots + Live Access Stream */}
      <div className="grid grid-cols-1 xl:grid-cols-5 gap-6">
        {/* Left 3 cols: Cache Memory Visualization */}
        <div className="xl:col-span-3 bg-white rounded-2xl border border-slate-200 p-5 shadow-xs">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <Layers className="w-4 h-4 text-indigo-600" />
              <h2 className="font-bold text-slate-900 text-base">
                Active Cache Memory ({entries.length}/{capacityInput})
              </h2>
            </div>
            <span className="text-xs font-mono text-slate-500">
              {activePolicy === 'FIFO' && 'Order: Oldest (Next Evict) → Newest'}
              {activePolicy === 'LRU' && 'Order: MRU Head → LRU Tail (Next Evict)'}
              {activePolicy === 'LFU' && 'Sorted by Frequency (Lowest + LRU = Next Evict)'}
            </span>
          </div>

          {entries.length === 0 ? (
            <div className="rounded-xl border border-dashed border-slate-300 p-10 text-center text-sm text-slate-400">
              Cache is empty. Click a resource above to trigger a MISS and insert it.
            </div>
          ) : (
            <div className="space-y-2.5">
              <AnimatePresence mode="popLayout">
                {entries.map((item, idx) => (
                  <motion.div
                    layout
                    key={item.key}
                    initial={{ opacity: 0, x: -16, scale: 0.97 }}
                    animate={{ opacity: 1, x: 0, scale: 1 }}
                    exit={{ opacity: 0, x: 24, scale: 0.95 }}
                    transition={{ type: 'spring', stiffness: 400, damping: 30 }}
                    className={`p-3.5 rounded-xl border flex items-center justify-between gap-3 ${
                      item.nextToEvict
                        ? 'bg-rose-50/70 border-rose-300'
                        : 'bg-slate-50/80 border-slate-200'
                    }`}
                  >
                    <div className="flex items-center gap-3 min-w-0">
                      <div className="w-7 h-7 rounded-lg bg-slate-900 text-white font-mono text-xs font-bold flex items-center justify-center shrink-0">
                        {idx + 1}
                      </div>
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <span className="font-mono font-bold text-sm text-slate-900">
                            {item.key}
                          </span>
                          {item.nextToEvict && (
                            <span className="px-2 py-0.5 rounded-md bg-rose-600 text-white text-[10px] font-bold uppercase flex items-center gap-1">
                              <Trash2 className="w-2.5 h-2.5" />
                              Next Evict
                            </span>
                          )}
                          {activePolicy === 'LRU' && idx === 0 && (
                            <span className="px-2 py-0.5 rounded-md bg-indigo-100 text-indigo-700 text-[10px] font-bold uppercase">
                              MRU Head
                            </span>
                          )}
                        </div>
                        <div className="text-xs text-slate-500 truncate">{item.title}</div>
                      </div>
                    </div>

                    <div className="flex items-center gap-2 shrink-0 text-xs font-mono">
                      <span className="px-2 py-1 rounded-lg bg-white border border-slate-200 text-slate-700">
                        freq: <strong>{item.frequency}</strong>
                      </span>
                      <span className="hidden sm:inline px-2 py-1 rounded-lg bg-white border border-slate-200 text-slate-500">
                        seq #{item.insertedOrder}
                      </span>
                    </div>
                  </motion.div>
                ))}
              </AnimatePresence>
            </div>
          )}
        </div>

        {/* Right 2 cols: Access Stream Log */}
        <div className="xl:col-span-2 bg-white rounded-2xl border border-slate-200 p-5 shadow-xs flex flex-col">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <Cpu className="w-4 h-4 text-indigo-600" />
              <h2 className="font-bold text-slate-900 text-base">Request Event Stream</h2>
            </div>
            <span className="text-xs text-slate-400 font-mono">{logs.length} events</span>
          </div>

          <div className="space-y-2 max-h-[380px] overflow-y-auto pr-1">
            <AnimatePresence initial={false}>
              {logs.map((log) => (
                <motion.div
                  key={log.step}
                  initial={{ opacity: 0, y: -10 }}
                  animate={{ opacity: 1, y: 0 }}
                  className="p-2.5 rounded-xl border border-slate-100 bg-slate-50/70 flex items-center justify-between gap-2 text-xs"
                >
                  <div className="flex items-center gap-2.5 min-w-0">
                    <span className="text-[10px] font-mono text-slate-400 w-6">
                      #{log.step}
                    </span>
                    <span
                      className={`px-2 py-0.5 rounded-md font-mono font-bold text-[10px] flex items-center gap-1 shrink-0 ${
                        log.status === 'HIT'
                          ? 'bg-emerald-100 text-emerald-700'
                          : 'bg-amber-100 text-amber-800'
                      }`}
                    >
                      {log.status === 'HIT' ? (
                        <Zap className="w-2.5 h-2.5" />
                      ) : (
                        <Database className="w-2.5 h-2.5" />
                      )}
                      {log.status}
                    </span>
                    <span className="font-mono font-semibold text-slate-800 truncate">
                      {log.key}
                    </span>
                  </div>

                  <div className="flex items-center gap-2 shrink-0 font-mono text-[10px]">
                    {log.evictedKey && (
                      <span className="text-rose-600 font-semibold">
                        -{log.evictedKey}
                      </span>
                    )}
                    <span className="text-slate-400">{log.latencyMs}ms</span>
                  </div>
                </motion.div>
              ))}
            </AnimatePresence>
          </div>
        </div>
      </div>
    </div>
  );
}

import { useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Cpu,
  Database,
  GitCompareArrows,
  HardDrive,
  Layers,
  RotateCcw,
  Sparkles,
} from 'lucide-react';

const DATASET_PRESETS = [1000, 5000, 10000, 25000, 50000];
const MEMORY_LIMIT_PRESETS = [16, 32, 64, 128];
const POLICIES = ['FIFO', 'LRU', 'LFU'];

const MEMORY_BADGE = {
  IDLE: 'bg-slate-100 text-slate-600 border-slate-200',
  WITHIN_LIMIT: 'bg-emerald-100 text-emerald-700 border-emerald-200',
  EXCEEDED: 'bg-rose-100 text-rose-700 border-rose-200',
  OPTIMIZED: 'bg-emerald-100 text-emerald-700 border-emerald-200',
};

const CACHE_BADGE = {
  DISABLED: 'bg-slate-100 text-slate-600 border-slate-200',
  ENABLED: 'bg-indigo-100 text-indigo-700 border-indigo-200',
  OPTIMIZED: 'bg-emerald-100 text-emerald-700 border-emerald-200',
};

export default function MemoryPressurePanel({
  memoryDemoState,
  onInjectWorkload,
  onOptimizeWorkload,
  onResetDemo,
  backendMode,
}) {
  const [datasetSizeInput, setDatasetSizeInput] = useState(
    memoryDemoState?.datasetSize > 0 ? memoryDemoState.datasetSize : 10000
  );
  const [memoryLimitInput, setMemoryLimitInput] = useState(
    memoryDemoState?.memoryLimitMb || 64
  );
  const [cacheCapacityInput, setCacheCapacityInput] = useState(
    memoryDemoState?.cacheCapacity || 16
  );
  const [selectedPolicy, setSelectedPolicy] = useState(
    memoryDemoState?.selectedPolicy || 'LRU'
  );
  const [busyAction, setBusyAction] = useState('');
  const [localError, setLocalError] = useState('');

  useEffect(() => {
    if (!memoryDemoState) return;
    if (memoryDemoState.datasetSize > 0) {
      setDatasetSizeInput(memoryDemoState.datasetSize);
    }
    if (memoryDemoState.memoryLimitMb) {
      setMemoryLimitInput(memoryDemoState.memoryLimitMb);
    }
    if (memoryDemoState.cacheCapacity) {
      setCacheCapacityInput(memoryDemoState.cacheCapacity);
    }
    if (memoryDemoState.selectedPolicy) {
      setSelectedPolicy(memoryDemoState.selectedPolicy);
    }
  }, [memoryDemoState]);

  const demo = memoryDemoState || {
    status: 'IDLE',
    memoryStatus: 'IDLE',
    cacheStatus: 'DISABLED',
    datasetSize: 0,
    keyPoolSize: 0,
    memoryLimitMb: memoryLimitInput,
    chunkSize: 250,
    chunksProcessed: 0,
    cacheCapacity: cacheCapacityInput,
    selectedPolicy,
    memoryUsageBeforeMb: 0,
    memoryUsageAfterMb: null,
    memorySavedMb: 0,
    memoryReductionPct: 0,
    memoryExceeded: false,
    errorMessage: '',
    activeResult: null,
    policyComparisons: {},
  };

  const hasInjected = demo.datasetSize > 0;
  const activeResult = demo.activeResult;
  const comparisons = demo.policyComparisons || {};
  const comparedEntries = POLICIES.map((pol) => comparisons[pol]).filter(Boolean);

  const bestCompareHitRate = useMemo(() => {
    if (comparedEntries.length < 2) return null;
    return Math.max(...comparedEntries.map((item) => item.hitRate ?? 0));
  }, [comparedEntries]);

  const scaleMaxMb = Math.max(
    demo.memoryUsageBeforeMb || 0,
    demo.memoryUsageAfterMb || 0,
    demo.memoryLimitMb || 64,
    1
  );
  const beforeBarPct = Math.min(100, ((demo.memoryUsageBeforeMb || 0) / scaleMaxMb) * 100);
  const afterBarPct =
    demo.memoryUsageAfterMb !== null && demo.memoryUsageAfterMb !== undefined
      ? Math.min(100, (demo.memoryUsageAfterMb / scaleMaxMb) * 100)
      : 0;
  const limitMarkerPct = Math.min(100, ((demo.memoryLimitMb || 64) / scaleMaxMb) * 100);

  const handleInject = async () => {
    setLocalError('');
    setBusyAction('inject');
    try {
      await onInjectWorkload({
        datasetSize: Math.min(50000, Math.max(100, Number(datasetSizeInput) || 10000)),
        memoryLimitMb: Math.min(2048, Math.max(4, Number(memoryLimitInput) || 64)),
        cacheCapacity: Math.min(128, Math.max(2, Number(cacheCapacityInput) || 16)),
        policy: selectedPolicy,
      });
    } catch (err) {
      setLocalError(err.message);
    } finally {
      setBusyAction('');
    }
  };

  const handleOptimizeAction = async (action) => {
    setLocalError('');
    setBusyAction(action);
    try {
      await onOptimizeWorkload({
        action,
        policy: selectedPolicy,
        cacheCapacity: Math.min(128, Math.max(2, Number(cacheCapacityInput) || 16)),
      });
    } catch (err) {
      setLocalError(err.message);
    } finally {
      setBusyAction('');
    }
  };

  const handleReset = async () => {
    setLocalError('');
    setBusyAction('reset');
    try {
      await onResetDemo();
      setDatasetSizeInput(10000);
      setMemoryLimitInput(64);
      setCacheCapacityInput(16);
      setSelectedPolicy('LRU');
    } catch (err) {
      setLocalError(err.message);
    } finally {
      setBusyAction('');
    }
  };

  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-5 sm:p-6 shadow-xs space-y-6">
      {/* Section Header & Status Indicators */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2 mb-1.5">
            <span className="px-2.5 py-0.5 rounded-full bg-indigo-100 text-indigo-700 text-[11px] font-bold uppercase tracking-wider">
              Scenario A &amp; B · Bounded RAM Simulation
            </span>
            <span
              className={`px-2.5 py-0.5 rounded-full border text-[11px] font-semibold ${
                MEMORY_BADGE[demo.memoryStatus] || MEMORY_BADGE.IDLE
              }`}
            >
              Memory Status: {demo.memoryStatus}
            </span>
            <span
              className={`px-2.5 py-0.5 rounded-full border text-[11px] font-semibold ${
                CACHE_BADGE[demo.cacheStatus] || CACHE_BADGE.DISABLED
              }`}
            >
              Cache Status: {demo.cacheStatus}
            </span>
            {backendMode === 'preview' && (
              <span className="px-2.5 py-0.5 rounded-full bg-amber-100 text-amber-800 text-[11px] font-semibold">
                Preview Engine
              </span>
            )}
          </div>
          <h2 className="text-xl font-bold text-slate-900 tracking-tight">
            Memory Pressure &amp; Cache Optimization
          </h2>
          <p className="text-xs sm:text-sm text-slate-500 mt-0.5">
            Simulate memory overflow under large datasets, then resolve pressure using chunked bounded cache memory and FIFO/LRU/LFU eviction policies.
          </p>
        </div>

        <button
          onClick={handleReset}
          disabled={busyAction !== ''}
          className="self-start lg:self-auto px-3.5 py-2 rounded-xl bg-white border border-slate-200 hover:bg-slate-50 text-slate-700 text-xs font-semibold flex items-center gap-1.5 shadow-xs cursor-pointer disabled:opacity-50"
        >
          <RotateCcw className="w-3.5 h-3.5" />
          Reset Demo
        </button>
      </div>

      {/* Controls Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4 p-4 rounded-xl bg-slate-50 border border-slate-200/80">
        {/* Dataset Size */}
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              Dataset Size (Requests)
            </label>
            <span className="font-mono text-xs font-bold text-slate-800">
              {Number(datasetSizeInput).toLocaleString()}
            </span>
          </div>
          <div className="flex flex-wrap gap-1">
            {DATASET_PRESETS.map((preset) => (
              <button
                key={preset}
                type="button"
                onClick={() => setDatasetSizeInput(preset)}
                className={`px-2 py-1 rounded-md font-mono text-[11px] font-semibold cursor-pointer border ${
                  Number(datasetSizeInput) === preset
                    ? 'bg-slate-900 text-white border-slate-900'
                    : 'bg-white text-slate-600 border-slate-200 hover:border-slate-300'
                }`}
              >
                {preset >= 1000 ? `${preset / 1000}k` : preset}
              </button>
            ))}
          </div>
          <input
            type="number"
            min={100}
            max={50000}
            step={500}
            value={datasetSizeInput}
            onChange={(e) => setDatasetSizeInput(e.target.value)}
            className="w-full px-2.5 py-1.5 rounded-lg bg-white border border-slate-200 text-xs font-mono text-slate-800"
          />
        </div>

        {/* Memory Limit */}
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              Memory Limit (MB)
            </label>
            <span className="font-mono text-xs font-bold text-slate-800">
              {memoryLimitInput} MB
            </span>
          </div>
          <div className="flex flex-wrap gap-1">
            {MEMORY_LIMIT_PRESETS.map((limit) => (
              <button
                key={limit}
                type="button"
                onClick={() => setMemoryLimitInput(limit)}
                className={`px-2 py-1 rounded-md font-mono text-[11px] font-semibold cursor-pointer border ${
                  Number(memoryLimitInput) === limit
                    ? 'bg-slate-900 text-white border-slate-900'
                    : 'bg-white text-slate-600 border-slate-200 hover:border-slate-300'
                }`}
              >
                {limit}MB
              </button>
            ))}
          </div>
          <input
            type="number"
            min={4}
            max={2048}
            step={4}
            value={memoryLimitInput}
            onChange={(e) => setMemoryLimitInput(e.target.value)}
            className="w-full px-2.5 py-1.5 rounded-lg bg-white border border-slate-200 text-xs font-mono text-slate-800"
          />
        </div>

        {/* Bounded Cache Capacity */}
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              Bounded Cache Capacity
            </label>
            <span className="font-mono text-xs font-bold text-indigo-700">
              {cacheCapacityInput} slots
            </span>
          </div>
          <input
            type="range"
            min={4}
            max={64}
            step={4}
            value={Math.min(64, Math.max(4, Number(cacheCapacityInput) || 16))}
            onChange={(e) => setCacheCapacityInput(Number(e.target.value))}
            className="w-full accent-indigo-600 cursor-pointer mt-1"
          />
          <div className="flex justify-between text-[10px] font-mono text-slate-400">
            <span>4</span>
            <span>16</span>
            <span>32</span>
            <span>48</span>
            <span>64 slots</span>
          </div>
        </div>

        {/* Replacement Policy Selector */}
        <div className="space-y-2">
          <label className="block text-[11px] font-semibold uppercase tracking-wider text-slate-500">
            Optimization Policy (FIFO / LRU / LFU)
          </label>
          <div className="grid grid-cols-3 gap-1.5 p-1 rounded-xl bg-slate-200/70">
            {POLICIES.map((pol) => (
              <button
                key={pol}
                type="button"
                onClick={() => setSelectedPolicy(pol)}
                className={`py-2 rounded-lg text-xs font-mono font-bold transition-colors cursor-pointer ${
                  selectedPolicy === pol
                    ? 'bg-slate-900 text-white shadow-xs'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {pol}
              </button>
            ))}
          </div>
          <div className="text-[11px] text-slate-500">
            Active pool size: {Math.max((Number(cacheCapacityInput) || 16) * 2, 16)} distinct keys
          </div>
        </div>
      </div>

      {/* Action Buttons Row */}
      <div className="flex flex-wrap items-center gap-2.5">
        <button
          onClick={handleInject}
          disabled={busyAction !== ''}
          className="px-4 py-2.5 rounded-xl bg-rose-600 hover:bg-rose-700 disabled:opacity-50 text-white text-xs font-semibold flex items-center gap-2 shadow-xs cursor-pointer transition-colors"
        >
          <Database className="w-4 h-4" />
          {busyAction === 'inject' ? 'Injecting...' : 'Inject Large Dataset'}
        </button>

        <button
          onClick={() => handleOptimizeAction('enable_cache')}
          disabled={!hasInjected || busyAction !== ''}
          className="px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 disabled:opacity-45 disabled:cursor-not-allowed text-white text-xs font-semibold flex items-center gap-2 shadow-xs cursor-pointer transition-colors"
        >
          <HardDrive className="w-4 h-4" />
          {busyAction === 'enable_cache' ? 'Enabling...' : 'Enable Cache Memory'}
        </button>

        <button
          onClick={() => handleOptimizeAction('optimize_policy')}
          disabled={!hasInjected || busyAction !== ''}
          className="px-4 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 disabled:opacity-45 disabled:cursor-not-allowed text-white text-xs font-semibold flex items-center gap-2 shadow-xs cursor-pointer transition-colors"
        >
          <Sparkles className="w-4 h-4" />
          {busyAction === 'optimize_policy'
            ? 'Optimizing...'
            : `Optimize Using Cache (${selectedPolicy})`}
        </button>

        <button
          onClick={() => handleOptimizeAction('compare_all')}
          disabled={!hasInjected || busyAction !== ''}
          className="px-4 py-2.5 rounded-xl bg-slate-900 hover:bg-slate-800 disabled:opacity-45 disabled:cursor-not-allowed text-white text-xs font-semibold flex items-center gap-2 shadow-xs cursor-pointer transition-colors"
        >
          <GitCompareArrows className="w-4 h-4" />
          {busyAction === 'compare_all' ? 'Comparing...' : 'Compare All Policies on Workload'}
        </button>

        {!hasInjected && (
          <span className="text-xs text-slate-400">
            Step 1: Click <strong>Inject Large Dataset</strong> to evaluate memory usage against the configured limit.
          </span>
        )}
      </div>

      {/* Warning / Error / Success State Banner */}
      {(localError || (demo.memoryExceeded && demo.errorMessage)) && (
        <div
          role="alert"
          className="rounded-xl border border-rose-300 bg-rose-50 p-4 flex items-start gap-3 text-rose-900"
        >
          <AlertTriangle className="w-5 h-5 text-rose-600 shrink-0 mt-0.5" />
          <div className="space-y-1">
            <div className="text-sm font-bold">
              {localError || demo.errorMessage}
            </div>
            {hasInjected && (
              <div className="text-xs text-rose-700">
                Simulated unoptimized footprint ({demo.memoryUsageBeforeMb} MB) exceeds the configured limit ({demo.memoryLimitMb} MB) for {demo.datasetSize.toLocaleString()} records. Use <strong>Enable Cache Memory</strong> or <strong>Optimize Using Cache</strong> to stream in {demo.chunkSize}-request chunks with bounded eviction.
              </div>
            )}
          </div>
        </div>
      )}

      {!demo.memoryExceeded &&
        (demo.status === 'CACHE_ENABLED' || demo.status === 'OPTIMIZED') &&
        activeResult && (
          <div className="rounded-xl border border-emerald-300 bg-emerald-50 p-4 flex items-start gap-3 text-emerald-950">
            <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0 mt-0.5" />
            <div className="text-xs sm:text-sm">
              <strong>Workload Processed Successfully ({activeResult.policy}):</strong>{' '}
              Streamed {activeResult.processedRequests.toLocaleString()} requests across{' '}
              {activeResult.chunksProcessed} bounded chunks, cutting RAM footprint from{' '}
              <span className="font-mono font-bold">{demo.memoryUsageBeforeMb} MB</span> to{' '}
              <span className="font-mono font-bold">{demo.memoryUsageAfterMb} MB</span> (saved{' '}
              <span className="font-mono font-bold">{demo.memorySavedMb} MB</span> /{' '}
              {demo.memoryReductionPct}%).
            </div>
          </div>
        )}

      {/* Memory Telemetry + Visualization */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* Left: Memory Usage Summary Cards & Comparison Bar Chart */}
        <div className="lg:col-span-2 rounded-xl border border-slate-200 p-4 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Cpu className="w-4 h-4 text-indigo-600" />
              <h3 className="text-sm font-bold text-slate-900">
                Memory Usage Visualization (Before vs After Optimization)
              </h3>
            </div>
            <span className="font-mono text-xs text-slate-500">
              Limit: {demo.memoryLimitMb} MB
            </span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
              <div className="text-[11px] font-semibold text-slate-500">Workload Size</div>
              <div className="text-base font-bold font-mono text-slate-900 mt-0.5">
                {hasInjected ? demo.datasetSize.toLocaleString() : '—'}
              </div>
            </div>
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
              <div className="text-[11px] font-semibold text-slate-500">Memory Limit</div>
              <div className="text-base font-bold font-mono text-slate-900 mt-0.5">
                {demo.memoryLimitMb} MB
              </div>
            </div>
            <div className="rounded-lg bg-rose-50/70 border border-rose-200 p-3">
              <div className="text-[11px] font-semibold text-rose-700">Before Optimization</div>
              <div className="text-base font-bold font-mono text-rose-700 mt-0.5">
                {hasInjected ? `${demo.memoryUsageBeforeMb} MB` : '—'}
              </div>
            </div>
            <div className="rounded-lg bg-emerald-50/70 border border-emerald-200 p-3">
              <div className="text-[11px] font-semibold text-emerald-700">After Optimization</div>
              <div className="text-base font-bold font-mono text-emerald-700 mt-0.5">
                {demo.memoryUsageAfterMb !== null && demo.memoryUsageAfterMb !== undefined
                  ? `${demo.memoryUsageAfterMb} MB`
                  : '—'}
              </div>
            </div>
          </div>

          {/* Visual Bar Comparison with Memory Limit Marker */}
          <div className="space-y-3 pt-1">
            <div>
              <div className="flex justify-between text-xs mb-1">
                <span className="font-semibold text-slate-700">
                  Unoptimized Full-Dataset Memory Usage
                </span>
                <span className="font-mono font-bold text-slate-700">
                  {hasInjected ? `${demo.memoryUsageBeforeMb} MB` : '0 MB'}
                </span>
              </div>
              <div className="relative h-6 w-full rounded-lg bg-slate-100 overflow-hidden border border-slate-200">
                <div
                  className={`h-full transition-all duration-300 ${
                    demo.memoryUsageBeforeMb > demo.memoryLimitMb
                      ? 'bg-rose-500'
                      : 'bg-amber-400'
                  }`}
                  style={{ width: `${beforeBarPct}%` }}
                />
                <div
                  title={`Memory Limit: ${demo.memoryLimitMb} MB`}
                  className="absolute top-0 bottom-0 w-0.5 bg-slate-900"
                  style={{ left: `${limitMarkerPct}%` }}
                />
              </div>
            </div>

            <div>
              <div className="flex justify-between text-xs mb-1">
                <span className="font-semibold text-slate-700">
                  Chunked + Bounded Cache Memory Usage
                </span>
                <span className="font-mono font-bold text-emerald-700">
                  {demo.memoryUsageAfterMb !== null && demo.memoryUsageAfterMb !== undefined
                    ? `${demo.memoryUsageAfterMb} MB`
                    : 'Pending optimization'}
                </span>
              </div>
              <div className="relative h-6 w-full rounded-lg bg-slate-100 overflow-hidden border border-slate-200">
                <div
                  className={`h-full transition-all duration-300 ${
                    demo.memoryUsageAfterMb !== null &&
                    demo.memoryUsageAfterMb > demo.memoryLimitMb
                      ? 'bg-rose-500'
                      : 'bg-emerald-500'
                  }`}
                  style={{ width: `${afterBarPct}%` }}
                />
                <div
                  title={`Memory Limit: ${demo.memoryLimitMb} MB`}
                  className="absolute top-0 bottom-0 w-0.5 bg-slate-900"
                  style={{ left: `${limitMarkerPct}%` }}
                />
              </div>
              <div className="flex items-center justify-between text-[11px] text-slate-500 mt-1">
                <span>Black vertical line = configured {demo.memoryLimitMb} MB threshold</span>
                {demo.memorySavedMb > 0 && (
                  <span className="font-mono font-semibold text-emerald-700">
                    Saved {demo.memorySavedMb} MB ({demo.memoryReductionPct}% reduction)
                  </span>
                )}
              </div>
            </div>
          </div>
        </div>

        {/* Right: Active Cache Execution Metrics */}
        <div className="rounded-xl border border-slate-200 p-4 space-y-3 flex flex-col justify-between">
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Layers className="w-4 h-4 text-indigo-600" />
                <h3 className="text-sm font-bold text-slate-900">
                  Bounded Cache Metrics
                </h3>
              </div>
              {activeResult && (
                <span className="px-2 py-0.5 rounded bg-slate-900 text-white font-mono text-[11px] font-bold">
                  {activeResult.policy}
                </span>
              )}
            </div>

            {activeResult ? (
              <>
                <div className="grid grid-cols-2 gap-2.5 text-xs">
                  <div className="rounded-lg bg-emerald-50/70 border border-emerald-200 p-2.5">
                    <div className="text-slate-500">Hits</div>
                    <div className="font-mono font-bold text-emerald-700 text-base">
                      {activeResult.hits.toLocaleString()}
                    </div>
                  </div>
                  <div className="rounded-lg bg-amber-50/70 border border-amber-200 p-2.5">
                    <div className="text-slate-500">Misses</div>
                    <div className="font-mono font-bold text-amber-700 text-base">
                      {activeResult.misses.toLocaleString()}
                    </div>
                  </div>
                  <div className="rounded-lg bg-rose-50/70 border border-rose-200 p-2.5">
                    <div className="text-slate-500">Evictions</div>
                    <div className="font-mono font-bold text-rose-700 text-base">
                      {activeResult.evictions.toLocaleString()}
                    </div>
                  </div>
                  <div className="rounded-lg bg-indigo-50/70 border border-indigo-200 p-2.5">
                    <div className="text-slate-500">Hit Rate</div>
                    <div className="font-mono font-bold text-indigo-700 text-base">
                      {activeResult.hitRate}%
                    </div>
                  </div>
                </div>

                <div className="text-xs text-slate-600 space-y-1 pt-1">
                  <div className="flex justify-between">
                    <span>Processed Requests:</span>
                    <span className="font-mono font-bold text-slate-900">
                      {activeResult.processedRequests.toLocaleString()}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span>Chunks Processed ({demo.chunkSize}/chunk):</span>
                    <span className="font-mono font-bold text-slate-900">
                      {activeResult.chunksProcessed}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span>Execution Time:</span>
                    <span className="font-mono font-bold text-slate-900">
                      {activeResult.executionTimeMs} ms
                    </span>
                  </div>
                </div>
              </>
            ) : (
              <div className="rounded-xl border border-dashed border-slate-200 p-6 text-center text-xs text-slate-400">
                {hasInjected
                  ? 'Run Enable Cache Memory or Optimize Using Cache to view bounded hit/miss/eviction metrics.'
                  : 'Inject a dataset to begin.'}
              </div>
            )}
          </div>

          {activeResult && activeResult.retainedKeys?.length > 0 && (
            <div className="pt-2 border-t border-slate-100">
              <div className="text-[11px] font-semibold text-slate-500 mb-1.5">
                Retained Cache Keys ({activeResult.retainedKeys.length}/{activeResult.cacheCapacity})
              </div>
              <div className="flex flex-wrap gap-1 max-h-20 overflow-y-auto">
                {activeResult.retainedKeys.map((key) => (
                  <span
                    key={key}
                    className="px-1.5 py-0.5 rounded bg-slate-100 border border-slate-200 font-mono text-[10px] text-slate-700"
                  >
                    {key}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Scenario B Policy Comparison on Identical Workload */}
      {comparedEntries.length > 0 && (
        <div className="rounded-xl border border-slate-200 p-4 space-y-3">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-bold text-slate-900">
                Workload Policy Comparison ({demo.datasetSize.toLocaleString()} requests · {demo.cacheCapacity} slots)
              </h3>
              <p className="text-xs text-slate-500">
                Executed on the exact same chunked workload and bounded capacity across each tested replacement policy.
              </p>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500 uppercase tracking-wider text-[11px]">
                  <th className="py-2 pr-4 font-semibold">Policy</th>
                  <th className="py-2 px-3 font-semibold">Processed</th>
                  <th className="py-2 px-3 font-semibold">Hits</th>
                  <th className="py-2 px-3 font-semibold">Misses</th>
                  <th className="py-2 px-3 font-semibold">Evictions</th>
                  <th className="py-2 px-3 font-semibold">Hit Rate</th>
                  <th className="py-2 px-3 font-semibold">Memory After</th>
                  <th className="py-2 px-3 font-semibold">Exec Time</th>
                  <th className="py-2 pl-3 font-semibold">Sample Retained Keys</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {POLICIES.map((pol) => {
                  const row = comparisons[pol];
                  if (!row) return null;
                  const isBest =
                    bestCompareHitRate !== null && row.hitRate === bestCompareHitRate;
                  return (
                    <tr
                      key={pol}
                      className={
                        pol === activeResult?.policy ? 'bg-indigo-50/40' : 'hover:bg-slate-50'
                      }
                    >
                      <td className="py-2.5 pr-4">
                        <div className="flex items-center gap-1.5">
                          <span className="font-mono font-bold text-slate-900">{pol}</span>
                          {isBest && (
                            <span className="px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-700 text-[10px] font-semibold">
                              Highest Hit Rate
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="py-2.5 px-3 font-mono text-slate-700">
                        {row.processedRequests.toLocaleString()}
                      </td>
                      <td className="py-2.5 px-3 font-mono font-semibold text-emerald-600">
                        {row.hits.toLocaleString()}
                      </td>
                      <td className="py-2.5 px-3 font-mono font-semibold text-amber-600">
                        {row.misses.toLocaleString()}
                      </td>
                      <td className="py-2.5 px-3 font-mono font-semibold text-rose-600">
                        {row.evictions.toLocaleString()}
                      </td>
                      <td className="py-2.5 px-3 font-mono font-bold text-indigo-600">
                        {row.hitRate}%
                      </td>
                      <td className="py-2.5 px-3 font-mono text-emerald-700">
                        {row.memoryUsageAfterMb} MB
                      </td>
                      <td className="py-2.5 px-3 font-mono text-slate-500">
                        {row.executionTimeMs} ms
                      </td>
                      <td className="py-2.5 pl-3 font-mono text-[10px] text-slate-600">
                        {row.retainedKeys.slice(0, 5).join(', ')}
                        {row.retainedKeys.length > 5
                          ? ` (+${row.retainedKeys.length - 5})`
                          : ''}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

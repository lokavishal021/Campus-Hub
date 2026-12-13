import { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import {
  Play,
  GitCompareArrows,
  ChevronLeft,
  ChevronRight,
  Sparkles,
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Cell,
} from 'recharts';
import { SEQUENCE_PRESETS } from '../data/mockData';
import { api } from '../services/api';

const POLICY_COLORS = {
  FIFO: '#f59e0b',
  LRU: '#4f46e5',
  LFU: '#10b981',
};

export default function PolicyComparisonPage() {
  const [selectedPreset, setSelectedPreset] = useState(SEQUENCE_PRESETS[0].id);
  const [capacity, setCapacity] = useState(SEQUENCE_PRESETS[0].recommendedCapacity);
  const [sequenceInput, setSequenceInput] = useState(SEQUENCE_PRESETS[0].keys.join(', '));
  const [comparison, setComparison] = useState(null);
  const [activeStep, setActiveStep] = useState(0);
  const [running, setRunning] = useState(false);

  const runComparison = async (seqArray, cap) => {
    setRunning(true);
    try {
      const res = await api.simulateSequence(seqArray, cap);
      setComparison(res);
      setActiveStep(Math.max(0, (res.totalRequests || 1) - 1));
    } finally {
      setRunning(false);
    }
  };

  useEffect(() => {
    runComparison(SEQUENCE_PRESETS[0].keys, SEQUENCE_PRESETS[0].recommendedCapacity);
  }, []);

  const handlePresetClick = (preset) => {
    setSelectedPreset(preset.id);
    setCapacity(preset.recommendedCapacity);
    setSequenceInput(preset.keys.join(', '));
    runComparison(preset.keys, preset.recommendedCapacity);
  };

  const handleCustomRun = (e) => {
    e.preventDefault();
    const parsed = sequenceInput
      .split(/[\s,]+/)
      .map((s) => s.trim())
      .filter(Boolean);
    if (parsed.length === 0) return;
    setSelectedPreset('custom');
    runComparison(parsed, capacity);
  };

  const chartData = comparison
    ? ['FIFO', 'LRU', 'LFU'].map((p) => ({
        policy: p,
        hitRate: comparison.results[p].hitRate,
        hits: comparison.results[p].hits,
        evictions: comparison.results[p].evictions,
      }))
    : [];

  const totalSteps = comparison?.totalRequests || 0;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 tracking-tight">
          FIFO vs. LRU vs. LFU — Side-by-Side Comparison
        </h1>
        <p className="text-sm text-slate-500 mt-0.5">
          Execute identical resource sequences across all 3 policies to inspect divergence points and exact evictions.
        </p>
      </div>

      {/* Presets + Custom Sequence Input */}
      <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs space-y-4">
        <div>
          <div className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2.5 flex items-center gap-1.5">
            <Sparkles className="w-3.5 h-3.5 text-indigo-600" />
            Faculty PDF &amp; Campus Workload Presets
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-2.5">
            {SEQUENCE_PRESETS.map((preset) => (
              <button
                key={preset.id}
                onClick={() => handlePresetClick(preset)}
                className={`p-3 rounded-xl border text-left transition-all cursor-pointer ${
                  selectedPreset === preset.id
                    ? 'border-indigo-500 bg-indigo-50/70 ring-2 ring-indigo-500/15'
                    : 'border-slate-200 hover:border-slate-300 bg-slate-50/50'
                }`}
              >
                <div className="font-semibold text-xs text-slate-900">{preset.name}</div>
                <div className="text-[11px] text-slate-500 mt-1 line-clamp-2">
                  {preset.description}
                </div>
              </button>
            ))}
          </div>
        </div>

        <form onSubmit={handleCustomRun} className="pt-3 border-t border-slate-100 flex flex-col md:flex-row gap-3">
          <div className="flex-1">
            <label className="block text-xs font-semibold text-slate-600 mb-1">
              Request Sequence (comma-separated keys)
            </label>
            <input
              type="text"
              value={sequenceInput}
              onChange={(e) => setSequenceInput(e.target.value)}
              className="w-full px-3.5 py-2 rounded-xl border border-slate-200 focus:border-indigo-500 outline-none text-xs font-mono text-slate-800"
            />
          </div>

          <div className="w-full md:w-36">
            <label className="block text-xs font-semibold text-slate-600 mb-1">
              Capacity
            </label>
            <input
              type="number"
              min={1}
              max={12}
              value={capacity}
              onChange={(e) => setCapacity(Math.max(1, Number(e.target.value) || 2))}
              className="w-full px-3.5 py-2 rounded-xl border border-slate-200 focus:border-indigo-500 outline-none text-xs font-mono text-slate-800"
            />
          </div>

          <div className="flex items-end">
            <button
              type="submit"
              disabled={running}
              className="w-full md:w-auto px-5 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold flex items-center justify-center gap-2 shadow-xs cursor-pointer"
            >
              <Play className="w-3.5 h-3.5" />
              Run All 3 Policies
            </button>
          </div>
        </form>
      </div>

      {/* Results Summary Cards + Chart */}
      {comparison && (
        <>
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
            {['FIFO', 'LRU', 'LFU'].map((pol) => {
              const r = comparison.results[pol];
              const maxHit = Math.max(
                comparison.results.FIFO.hitRate,
                comparison.results.LRU.hitRate,
                comparison.results.LFU.hitRate
              );
              const isWinner = r.hitRate === maxHit && maxHit > 0;
              return (
                <motion.div
                  key={pol}
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  className={`bg-white rounded-2xl border p-5 shadow-xs ${
                    isWinner ? 'border-indigo-400 ring-2 ring-indigo-500/10' : 'border-slate-200'
                  }`}
                >
                  <div className="flex items-center justify-between mb-3">
                    <span className="font-mono font-bold text-base text-slate-900">{pol}</span>
                    {isWinner ? (
                      <span className="px-2 py-0.5 rounded-md bg-emerald-100 text-emerald-700 text-[10px] font-bold uppercase">
                        Best Hit Rate
                      </span>
                    ) : pol === 'FIFO' ? (
                      <span className="px-2 py-0.5 rounded-md bg-amber-100 text-amber-800 text-[10px] font-bold uppercase">
                        Naive Baseline
                      </span>
                    ) : null}
                  </div>

                  <div className="text-3xl font-bold font-mono text-slate-900">
                    {r.hitRate}%
                  </div>
                  <div className="text-xs text-slate-500 mt-1">
                    {r.hits} hits · {r.misses} misses · {r.evictions} evictions ·{' '}
                    <span className="font-mono">{r.executionTimeMs}ms</span>
                  </div>
                </motion.div>
              );
            })}
          </div>

          {/* Interactive Step-by-Step Trace Debugger + Bar Chart */}
          <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
            {/* Trace Debugger */}
            <div className="xl:col-span-2 bg-white rounded-2xl border border-slate-200 p-5 shadow-xs space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <GitCompareArrows className="w-4 h-4 text-indigo-600" />
                  <h2 className="font-bold text-slate-900 text-base">
                    Step-by-Step Cache State Inspector
                  </h2>
                </div>

                <div className="flex items-center gap-2">
                  <button
                    onClick={() => setActiveStep((s) => Math.max(0, s - 1))}
                    disabled={activeStep <= 0}
                    className="p-1.5 rounded-lg border border-slate-200 hover:bg-slate-100 disabled:opacity-40 cursor-pointer"
                  >
                    <ChevronLeft className="w-4 h-4" />
                  </button>
                  <span className="text-xs font-mono font-semibold text-slate-700 px-2">
                    Step {activeStep + 1} / {totalSteps}
                  </span>
                  <button
                    onClick={() => setActiveStep((s) => Math.min(totalSteps - 1, s + 1))}
                    disabled={activeStep >= totalSteps - 1}
                    className="p-1.5 rounded-lg border border-slate-200 hover:bg-slate-100 disabled:opacity-40 cursor-pointer"
                  >
                    <ChevronRight className="w-4 h-4" />
                  </button>
                </div>
              </div>

              {/* Timeline step pills */}
              <div className="flex flex-wrap gap-1.5">
                {comparison.results.LRU.trace.map((stepObj, i) => (
                  <button
                    key={i}
                    onClick={() => setActiveStep(i)}
                    className={`px-2.5 py-1 rounded-lg font-mono text-[11px] font-semibold transition-all cursor-pointer ${
                      activeStep === i
                        ? 'bg-indigo-600 text-white shadow-xs'
                        : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                    }`}
                  >
                    {i + 1}:{stepObj.key}
                  </button>
                ))}
              </div>

              {/* State at selected step across all 3 policies */}
              <div className="grid grid-cols-1 md:grid-cols-3 gap-3 pt-2">
                {['FIFO', 'LRU', 'LFU'].map((pol) => {
                  const stepData = comparison.results[pol].trace[activeStep];
                  if (!stepData) return null;
                  return (
                    <div
                      key={pol}
                      className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 space-y-2.5"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-mono font-bold text-xs text-slate-900">{pol}</span>
                        <span
                          className={`px-2 py-0.5 rounded text-[10px] font-mono font-bold ${
                            stepData.status === 'HIT'
                              ? 'bg-emerald-100 text-emerald-700'
                              : 'bg-amber-100 text-amber-800'
                          }`}
                        >
                          {stepData.status}
                        </span>
                      </div>

                      {stepData.evicted && (
                        <div className="text-[11px] font-mono text-rose-600 bg-rose-50 border border-rose-200 rounded-lg px-2 py-1">
                          Evicted: <strong>{stepData.evicted}</strong>
                        </div>
                      )}

                      <div className="space-y-1">
                        {stepData.state.map((slot, idx) => (
                          <div
                            key={slot.key}
                            className="flex items-center justify-between px-2.5 py-1.5 rounded-lg bg-white border border-slate-200 text-[11px] font-mono"
                          >
                            <span className="truncate font-semibold text-slate-800">
                              {idx + 1}. {slot.key}
                            </span>
                            <span className="text-slate-400">f:{slot.frequency}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Hit Rate Comparison Chart */}
            <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs flex flex-col">
              <h2 className="font-bold text-slate-900 text-base mb-1">Hit Rate Comparison</h2>
              <p className="text-xs text-slate-500 mb-4">
                Identical request sequence · Capacity {comparison.capacity}
              </p>
              <div className="flex-1 min-h-[240px]">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData} margin={{ top: 10, right: 10, left: -16, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                    <XAxis dataKey="policy" tick={{ fontSize: 12, fill: '#475569' }} />
                    <YAxis domain={[0, 100]} unit="%" tick={{ fontSize: 11, fill: '#64748b' }} />
                    <Tooltip
                      formatter={(val) => [`${val}%`, 'Hit Rate']}
                      contentStyle={{
                        borderRadius: '12px',
                        border: '1px solid #e2e8f0',
                        fontSize: '12px',
                      }}
                    />
                    <Bar dataKey="hitRate" radius={[8, 8, 0, 0]} maxBarSize={56}>
                      {chartData.map((entry) => (
                        <Cell key={entry.policy} fill={POLICY_COLORS[entry.policy]} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}

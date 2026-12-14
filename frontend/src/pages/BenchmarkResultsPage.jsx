import { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import {
  BarChart3,
  Play,
  Download,
  TrendingUp,
  AlertCircle,
  CheckCircle2,
  Layers,
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  LineChart,
  Line,
} from 'recharts';
import { api } from '../services/api';

const LARGE_REQUEST_OPTIONS = [10000, 20000, 30000, 50000];

export default function BenchmarkResultsPage({ backendMode }) {
  const [capacity, setCapacity] = useState(5);
  const [requestCount, setRequestCount] = useState(600);
  const [largeRequestCount, setLargeRequestCount] = useState(10000);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);

  const executeBenchmarks = async (
    cap = capacity,
    count = requestCount,
    largeCount = largeRequestCount
  ) => {
    setLoading(true);
    try {
      const res = await api.runBenchmarks(cap, count, largeCount, 2);
      setData(res);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    executeBenchmarks(capacity, requestCount, largeRequestCount);
  }, [backendMode]);

  const exportReport = () => {
    if (!data) return;
    const blob = new Blob([JSON.stringify(data, null, 2)], {
      type: 'application/json',
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `campushub_benchmark_cap${capacity}_n${requestCount}_large${largeRequestCount}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const isLiveBackend = data?.source === 'live-backend';
  const isPreviewEngine = data ? !isLiveBackend : backendMode === 'preview';

  const recency = data?.workloads?.recencyBiased?.metrics;
  const zipf = data?.workloads?.zipfian?.metrics;
  const largeDiffWorkload = data?.workloads?.largePolicyDifference;
  const largeDiff = largeDiffWorkload?.metrics;

  const groupedBarData =
    recency && zipf
      ? [
          {
            workload: 'Recency-Biased',
            FIFO: recency.FIFO.hitRate,
            LRU: recency.LRU.hitRate,
            LFU: recency.LFU.hitRate,
          },
          {
            workload: 'Skewed / Zipfian',
            FIFO: zipf.FIFO.hitRate,
            LRU: zipf.LRU.hitRate,
            LFU: zipf.LFU.hitRate,
          },
        ]
      : [];

  const largeChartData = largeDiff
    ? ['FIFO', 'LRU', 'LFU'].map((pol) => ({
        policy: pol,
        hitRate: largeDiff[pol].hitRate,
        missRate:
          largeDiff[pol].missRate ??
          Number((100 - largeDiff[pol].hitRate).toFixed(2)),
      }))
    : [];

  const recencyGap =
    recency ? (recency.LRU.hitRate - recency.FIFO.hitRate).toFixed(1) : '0.0';
  const zipfGap =
    zipf ? (zipf.LFU.hitRate - zipf.FIFO.hitRate).toFixed(1) : '0.0';

  const largeKeysLabel = (largeDiffWorkload?.keys || ['A', 'B', 'C']).join(', ');
  const largeCapValue = largeDiffWorkload?.capacity ?? data?.largeCapacity ?? 2;
  const largeReqValue =
    largeDiffWorkload?.requestCount ?? data?.largeRequestCount ?? largeRequestCount;

  const formatMissRate = (row) =>
    row.missRate !== undefined ? row.missRate : Number((100 - row.hitRate).toFixed(2));

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1 flex-wrap">
            <span className="px-2.5 py-0.5 rounded-full bg-emerald-100 text-emerald-700 text-[11px] font-bold uppercase tracking-wider">
              Mandatory Faculty Benchmark
            </span>
            {isLiveBackend ? (
              <span className="px-2.5 py-0.5 rounded-full bg-emerald-50 border border-emerald-200 text-emerald-700 text-[11px] font-semibold inline-flex items-center gap-1">
                <CheckCircle2 className="w-3 h-3" />
                Python Backend · Live
              </span>
            ) : (
              isPreviewEngine && (
                <span className="px-2.5 py-0.5 rounded-full bg-amber-100 text-amber-800 text-[11px] font-semibold">
                  Preview Mode — Local JS Simulation (Not Backend)
                </span>
              )
            )}
          </div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight">
            Benchmark Results: Recency-Biased, Zipfian &amp; Large Dataset
          </h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Proving why FIFO fails and demonstrating that neither LRU nor LFU wins every workload.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <button
            onClick={exportReport}
            disabled={!data}
            className="px-3.5 py-2 rounded-xl bg-white border border-slate-200 hover:bg-slate-50 text-slate-700 text-xs font-semibold flex items-center gap-1.5 cursor-pointer"
          >
            <Download className="w-3.5 h-3.5" />
            Export JSON
          </button>
          <button
            onClick={() => executeBenchmarks(capacity, requestCount, largeRequestCount)}
            disabled={loading}
            className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold flex items-center gap-1.5 shadow-xs cursor-pointer"
          >
            <Play className="w-3.5 h-3.5" />
            {loading ? 'Running...' : 'Re-run Benchmark'}
          </button>
        </div>
      </div>

      {/* Benchmark Parameters */}
      <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-xs flex flex-wrap items-center gap-6">
        <div>
          <label className="block text-xs font-semibold text-slate-500 mb-1">
            Cache Capacity (n)
          </label>
          <select
            value={capacity}
            onChange={(e) => {
              const cap = Number(e.target.value);
              setCapacity(cap);
              executeBenchmarks(cap, requestCount, largeRequestCount);
            }}
            className="px-3 py-1.5 rounded-xl border border-slate-200 text-xs font-mono font-semibold bg-slate-50 outline-none"
          >
            {[3, 4, 5, 6, 8].map((c) => (
              <option key={c} value={c}>
                Capacity = {c}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-500 mb-1">
            Simulated Requests (N)
          </label>
          <select
            value={requestCount}
            onChange={(e) => {
              const n = Number(e.target.value);
              setRequestCount(n);
              executeBenchmarks(capacity, n, largeRequestCount);
            }}
            className="px-3 py-1.5 rounded-xl border border-slate-200 text-xs font-mono font-semibold bg-slate-50 outline-none"
          >
            {[300, 600, 1000, 2000].map((n) => (
              <option key={n} value={n}>
                {n} requests
              </option>
            ))}
          </select>
        </div>

        {isLiveBackend ? (
          <div className="flex-1 min-w-[240px] flex items-center gap-2 text-xs text-emerald-700 font-medium">
            <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
            <span>
              Python Backend · Live — Workloads executed via{' '}
              <code className="font-mono">POST /api/benchmarks/run</code> (
              <code className="font-mono">benchmark_service.py</code>).
            </span>
          </div>
        ) : isPreviewEngine ? (
          <div className="flex-1 min-w-[240px] flex items-center gap-2 text-xs text-amber-700">
            <AlertCircle className="w-4 h-4 text-amber-600 shrink-0" />
            <span>
              Preview Mode active — running local JS simulation in browser (not Python backend
              execution). Connect FastAPI in Backend Settings to run{' '}
              <code className="font-mono">POST /api/benchmarks/run</code>.
            </span>
          </div>
        ) : (
          <div className="flex-1 min-w-[240px] flex items-center gap-2 text-xs text-slate-500">
            <AlertCircle className="w-4 h-4 text-indigo-500 shrink-0" />
            <span>Running benchmarks on FastAPI Python backend...</span>
          </div>
        )}
      </div>

      {/* Large Policy Difference Benchmark Section */}
      {largeDiff && (
        <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs space-y-5">
          <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 border-b border-slate-100 pb-4">
            <div>
              <div className="flex items-center gap-2 flex-wrap mb-1">
                <span className="px-2.5 py-0.5 rounded-full bg-indigo-100 text-indigo-700 text-[11px] font-bold uppercase tracking-wider inline-flex items-center gap-1">
                  <Layers className="w-3 h-3" />
                  Large Policy Difference Benchmark
                </span>
                <span className="px-2 py-0.5 rounded-md bg-slate-100 text-slate-700 text-[11px] font-mono font-semibold">
                  Keys: {largeKeysLabel}
                </span>
                <span className="px-2 py-0.5 rounded-md bg-slate-100 text-slate-700 text-[11px] font-mono font-semibold">
                  Capacity: {largeCapValue} slots
                </span>
                <span className="px-2 py-0.5 rounded-md bg-slate-100 text-slate-700 text-[11px] font-mono font-semibold">
                  Requests: {largeReqValue.toLocaleString()}
                </span>
                <span
                  className={`px-2 py-0.5 rounded-md text-[11px] font-semibold ${
                    isLiveBackend
                      ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                      : 'bg-amber-50 text-amber-800 border border-amber-200'
                  }`}
                >
                  {isLiveBackend ? 'Python Backend · Live' : 'Preview JS Simulation'}
                </span>
              </div>
              <h2 className="text-lg font-bold text-slate-900">
                {largeDiffWorkload.label}
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                {largeDiffWorkload.description}
              </p>
            </div>

            <div className="shrink-0">
              <label className="block text-xs font-semibold text-slate-500 mb-1">
                Large Dataset Requests
              </label>
              <select
                value={largeRequestCount}
                onChange={(e) => {
                  const n = Number(e.target.value);
                  setLargeRequestCount(n);
                  executeBenchmarks(capacity, requestCount, n);
                }}
                className="px-3 py-1.5 rounded-xl border border-slate-200 text-xs font-mono font-semibold bg-slate-50 outline-none"
              >
                {LARGE_REQUEST_OPTIONS.map((n) => (
                  <option key={n} value={n}>
                    {n.toLocaleString()} requests
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 xl:grid-cols-5 gap-5 items-stretch">
            {/* Side-by-side FIFO, LRU, LFU Cards */}
            <div className="xl:col-span-3 grid grid-cols-1 sm:grid-cols-3 gap-3.5">
              {[
                { key: 'FIFO', accent: 'border-amber-200 bg-amber-50/40', badge: 'bg-amber-100 text-amber-800' },
                { key: 'LRU', accent: 'border-indigo-200 bg-indigo-50/40', badge: 'bg-indigo-100 text-indigo-800' },
                { key: 'LFU', accent: 'border-emerald-200 bg-emerald-50/40', badge: 'bg-emerald-100 text-emerald-800' },
              ].map(({ key, accent, badge }) => {
                const m = largeDiff[key];
                const missRate = formatMissRate(m);
                return (
                  <div key={key} className={`rounded-xl border p-4 flex flex-col justify-between ${accent}`}>
                    <div>
                      <div className="flex items-center justify-between mb-2">
                        <span className={`px-2 py-0.5 rounded-md font-mono text-xs font-bold ${badge}`}>
                          {key}
                        </span>
                        <span className="font-mono text-[11px] text-slate-500">
                          {m.executionTimeMs} ms
                        </span>
                      </div>
                      <div className="text-2xl font-bold font-mono text-slate-900">
                        {m.hitRate}%
                      </div>
                      <div className="text-[11px] text-slate-500">
                        Hit Rate · Miss Rate: <span className="font-mono font-semibold">{missRate}%</span>
                      </div>
                    </div>

                    <div className="mt-4 pt-3 border-t border-slate-200/70 space-y-1 text-xs font-mono">
                      <div className="flex justify-between">
                        <span className="text-slate-500">Hits</span>
                        <span className="font-semibold text-emerald-700">{m.hits.toLocaleString()}</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-slate-500">Misses</span>
                        <span className="font-semibold text-amber-700">{m.misses.toLocaleString()}</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-slate-500">Evictions</span>
                        <span className="font-semibold text-rose-600">{m.evictions.toLocaleString()}</span>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>

            {/* Side-by-side Hit-Rate & Miss-Rate Chart */}
            <div className="xl:col-span-2 rounded-xl border border-slate-200 p-4 bg-slate-50/50">
              <div className="text-xs font-bold text-slate-800 mb-1">
                Hit Rate vs. Miss Rate ({largeReqValue.toLocaleString()} requests)
              </div>
              <div className="text-[11px] text-slate-500 mb-3">
                Identical 3-key sequence across FIFO, LRU, and LFU (Capacity = {largeCapValue})
              </div>
              <div className="h-52">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={largeChartData} margin={{ top: 6, right: 8, left: -16, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                    <XAxis dataKey="policy" tick={{ fontSize: 12, fill: '#334155' }} />
                    <YAxis domain={[0, 100]} unit="%" tick={{ fontSize: 11, fill: '#64748b' }} />
                    <Tooltip
                      formatter={(v) => [`${v}%`]}
                      contentStyle={{ borderRadius: '12px', border: '1px solid #e2e8f0', fontSize: '12px' }}
                    />
                    <Legend wrapperStyle={{ fontSize: '11px' }} />
                    <Bar dataKey="hitRate" name="Hit Rate (%)" fill="#4f46e5" radius={[6, 6, 0, 0]} />
                    <Bar dataKey="missRate" name="Miss Rate (%)" fill="#f59e0b" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Headline Trade-off Insights */}
      {recency && zipf && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            className="rounded-2xl bg-indigo-50/80 border border-indigo-200 p-5"
          >
            <div className="flex items-center justify-between mb-1">
              <span className="text-xs font-bold uppercase tracking-wider text-indigo-700">
                Workload A · Recency-Biased Winner: LRU
              </span>
              <TrendingUp className="w-4 h-4 text-indigo-600" />
            </div>
            <div className="text-2xl font-bold text-slate-900 font-mono">
              +{recencyGap}% hit rate over FIFO
            </div>
            <p className="text-xs text-slate-600 mt-1">
              LRU ({recency.LRU.hitRate}%) adapts immediately when students switch subjects, whereas LFU ({recency.LFU.hitRate}%) holds stale high-frequency notes and FIFO ({recency.FIFO.hitRate}%) ignores recency.
            </p>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.05 }}
            className="rounded-2xl bg-emerald-50/80 border border-emerald-200 p-5"
          >
            <div className="flex items-center justify-between mb-1">
              <span className="text-xs font-bold uppercase tracking-wider text-emerald-700">
                Workload B · Zipfian Skew Winner: LFU
              </span>
              <TrendingUp className="w-4 h-4 text-emerald-600" />
            </div>
            <div className="text-2xl font-bold text-slate-900 font-mono">
              +{zipfGap}% hit rate over FIFO
            </div>
            <p className="text-xs text-slate-600 mt-1">
              LFU ({zipf.LFU.hitRate}%) locks popular PYQs &amp; lab manuals in cache even when rare notes pass through, outperforming LRU ({zipf.LRU.hitRate}%) and FIFO ({zipf.FIFO.hitRate}%).
            </p>
          </motion.div>
        </div>
      )}

      {/* Charts Row */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        {/* Grouped Bar Chart: Workload A vs B */}
        <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs">
          <div className="flex items-center gap-2 mb-1">
            <BarChart3 className="w-4 h-4 text-indigo-600" />
            <h2 className="font-bold text-slate-900 text-base">
              Hit Rate Across Both Workloads (%)
            </h2>
          </div>
          <p className="text-xs text-slate-500 mb-4">
            Notice the crossover: LRU wins Recency-Biased; LFU wins Skewed/Zipfian.
          </p>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={groupedBarData} margin={{ top: 10, right: 12, left: -12, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                <XAxis dataKey="workload" tick={{ fontSize: 12, fill: '#334155' }} />
                <YAxis domain={[0, 100]} unit="%" tick={{ fontSize: 11, fill: '#64748b' }} />
                <Tooltip
                  formatter={(v) => [`${v}%`]}
                  contentStyle={{ borderRadius: '12px', border: '1px solid #e2e8f0', fontSize: '12px' }}
                />
                <Legend wrapperStyle={{ fontSize: '12px' }} />
                <Bar dataKey="FIFO" name="FIFO (Baseline)" fill="#f59e0b" radius={[6, 6, 0, 0]} />
                <Bar dataKey="LRU" name="LRU" fill="#4f46e5" radius={[6, 6, 0, 0]} />
                <Bar dataKey="LFU" name="LFU" fill="#10b981" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Capacity Scaling Chart (Zipfian) */}
        <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs">
          <div className="flex items-center gap-2 mb-1">
            <TrendingUp className="w-4 h-4 text-emerald-600" />
            <h2 className="font-bold text-slate-900 text-base">
              Hit Rate Scaling vs. Cache Capacity (Zipfian)
            </h2>
          </div>
          <p className="text-xs text-slate-500 mb-4">
            Measuring hit rate improvement as cache slots increase from 2 to 10.
          </p>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart
                data={data?.capacityScaling || []}
                margin={{ top: 10, right: 12, left: -12, bottom: 0 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                <XAxis
                  dataKey="capacity"
                  tickFormatter={(v) => `Cap ${v}`}
                  tick={{ fontSize: 11, fill: '#475569' }}
                />
                <YAxis domain={[0, 100]} unit="%" tick={{ fontSize: 11, fill: '#64748b' }} />
                <Tooltip
                  formatter={(v) => [`${v}%`]}
                  contentStyle={{ borderRadius: '12px', border: '1px solid #e2e8f0', fontSize: '12px' }}
                />
                <Legend wrapperStyle={{ fontSize: '12px' }} />
                <Line
                  type="monotone"
                  dataKey="zipfFIFO"
                  name="FIFO"
                  stroke="#f59e0b"
                  strokeWidth={2.5}
                  dot={{ r: 3.5 }}
                />
                <Line
                  type="monotone"
                  dataKey="zipfLRU"
                  name="LRU"
                  stroke="#4f46e5"
                  strokeWidth={2.5}
                  dot={{ r: 3.5 }}
                />
                <Line
                  type="monotone"
                  dataKey="zipfLFU"
                  name="LFU"
                  stroke="#10b981"
                  strokeWidth={2.5}
                  dot={{ r: 3.5 }}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Detailed Measured Metrics Table */}
      {recency && zipf && (
        <div className="bg-white rounded-2xl border border-slate-200 shadow-xs overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-100">
            <h2 className="font-bold text-slate-900 text-base">
              Recorded Benchmark Metrics (Standard Cap = {capacity}, N = {requestCount} · Large Cap = {largeCapValue}, N = {largeReqValue.toLocaleString()})
            </h2>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-900 text-slate-200 uppercase tracking-wider">
                <tr>
                  <th className="px-5 py-3">Workload</th>
                  <th className="px-5 py-3">Policy</th>
                  <th className="px-5 py-3">Hits</th>
                  <th className="px-5 py-3">Misses</th>
                  <th className="px-5 py-3">Hit Rate</th>
                  <th className="px-5 py-3">Miss Rate</th>
                  <th className="px-5 py-3">Evictions</th>
                  <th className="px-5 py-3">Exec Time</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 font-mono">
                {[
                  ...(largeDiff ? [{ label: `Large Policy Diff (${largeKeysLabel})`, m: largeDiff }] : []),
                  { label: 'Recency-Biased', m: recency },
                  { label: 'Skewed / Zipfian', m: zipf },
                ].flatMap((group) =>
                  ['FIFO', 'LRU', 'LFU'].map((pol) => {
                    const row = group.m[pol];
                    return (
                      <tr key={`${group.label}-${pol}`} className="hover:bg-slate-50">
                        <td className="px-5 py-3 font-sans font-semibold text-slate-800">
                          {group.label}
                        </td>
                        <td className="px-5 py-3 font-bold text-indigo-700">{pol}</td>
                        <td className="px-5 py-3 text-emerald-700">{row.hits.toLocaleString()}</td>
                        <td className="px-5 py-3 text-amber-700">{row.misses.toLocaleString()}</td>
                        <td className="px-5 py-3 font-bold text-slate-900">{row.hitRate}%</td>
                        <td className="px-5 py-3 text-slate-700">{formatMissRate(row)}%</td>
                        <td className="px-5 py-3 text-rose-600">{row.evictions.toLocaleString()}</td>
                        <td className="px-5 py-3 text-slate-500">{row.executionTimeMs} ms</td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

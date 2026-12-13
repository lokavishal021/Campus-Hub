import { motion } from 'framer-motion';
import {
  BookOpen,
  Cpu,
  Flame,
  Calendar,
  Clock,
  ArrowRight,
  Bell,
  Sparkles,
  Layers,
} from 'lucide-react';
import { StaggerContainer, StaggerItem } from '../components/MotionPrimitives';

export default function OverviewPage({
  resources,
  cacheStats,
  timetable,
  announcements,
  onOpenResource,
  onNavigate,
  onSelectSubject,
}) {
  const topResources = [...resources]
    .sort((a, b) => (b.accessCount || 0) - (a.accessCount || 0))
    .slice(0, 4);

  const subjectCounts = resources.reduce((acc, r) => {
    acc[r.subject] = (acc[r.subject] || 0) + 1;
    return acc;
  }, {});

  const recentLogs = (cacheStats?.recentLogs || []).slice(0, 4);
  const resourceByKey = resources.reduce((acc, r) => {
    acc[r.cacheKey] = r;
    return acc;
  }, {});

  const mondayClasses = timetable.filter((c) => c.day === 'Monday');
  const cachedKeys = new Set((cacheStats?.entries || []).map((e) => e.key));

  return (
    <div className="space-y-6">
      {/* Top Greeting Banner (Reference Image 2 inspired, zero auth) */}
      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        className="rounded-2xl bg-gradient-to-r from-[#0B1221] via-[#13203B] to-indigo-950 text-white p-6 sm:p-7 shadow-lg relative overflow-hidden"
      >
        <div className="absolute right-0 top-0 w-72 h-72 bg-indigo-500/15 rounded-full blur-3xl -translate-y-1/2 translate-x-1/4 pointer-events-none" />

        <div className="relative z-10 flex flex-col lg:flex-row lg:items-center justify-between gap-5">
          <div>
            <div className="inline-flex items-center gap-2 px-2.5 py-1 rounded-full bg-white/10 border border-white/15 text-[11px] font-semibold text-indigo-200 mb-3">
              <Sparkles className="w-3.5 h-3.5 text-indigo-300" />
              Y24 Academic Semester · Cache-Accelerated Portal
            </div>
            <h1 className="text-2xl sm:text-3xl font-bold tracking-tight">
              Welcome to CampusHub
            </h1>
            <p className="text-slate-300 text-sm mt-1.5 max-w-2xl">
              Centralized academic notes, PYQs, lab manuals, and timetables — backed by live{' '}
              <span className="text-white font-semibold">FIFO, LRU &amp; LFU</span> cache eviction
              intelligence.
            </p>
          </div>

          <div className="flex flex-wrap gap-2.5 shrink-0">
            <button
              onClick={() => onNavigate('resources')}
              className="px-4 py-2.5 rounded-xl bg-white text-slate-900 hover:bg-slate-100 text-sm font-semibold flex items-center gap-2 transition-colors cursor-pointer"
            >
              <BookOpen className="w-4 h-4 text-indigo-600" />
              Browse Library
            </button>
            <button
              onClick={() => onNavigate('cache-intelligence')}
              className="px-4 py-2.5 rounded-xl bg-indigo-500/20 hover:bg-indigo-500/30 border border-indigo-400/30 text-white text-sm font-semibold flex items-center gap-2 transition-colors cursor-pointer"
            >
              <Cpu className="w-4 h-4 text-indigo-300" />
              Open Cache Engine
            </button>
          </div>
        </div>
      </motion.div>

      {/* KPI Metric Strip */}
      <StaggerContainer className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <StaggerItem>
          <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider">
                Academic Resources
              </span>
              <div className="w-9 h-9 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center">
                <BookOpen className="w-4 h-4" />
              </div>
            </div>
            <div className="text-3xl font-bold text-slate-900 mt-2">{resources.length}</div>
            <div className="text-xs text-slate-500 mt-1">Notes, PYQs, Lab Manuals &amp; Tasks</div>
          </div>
        </StaggerItem>

        <StaggerItem>
          <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider">
                Active Policy
              </span>
              <div className="w-9 h-9 rounded-xl bg-emerald-50 text-emerald-600 flex items-center justify-center">
                <Cpu className="w-4 h-4" />
              </div>
            </div>
            <div className="flex items-baseline gap-2 mt-2">
              <span className="text-3xl font-bold text-slate-900 font-mono">
                {cacheStats?.policy || 'LRU'}
              </span>
              <span className="text-xs font-semibold text-emerald-600 bg-emerald-50 px-2 py-0.5 rounded-md">
                {cacheStats?.hitRate ?? 0}% hit rate
              </span>
            </div>
            <div className="text-xs text-slate-500 mt-1">
              {cacheStats?.hits ?? 0} hits · {cacheStats?.misses ?? 0} misses ·{' '}
              {cacheStats?.evictions ?? 0} evictions
            </div>
          </div>
        </StaggerItem>

        <StaggerItem>
          <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider">
                Cache Capacity
              </span>
              <div className="w-9 h-9 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center">
                <Layers className="w-4 h-4" />
              </div>
            </div>
            <div className="text-3xl font-bold text-slate-900 mt-2 font-mono">
              {cacheStats?.entries?.length ?? 0} / {cacheStats?.capacity ?? 4}
            </div>
            <div className="text-xs text-slate-500 mt-1">
              Avg latency: <span className="font-mono">{cacheStats?.avgLatencyMs ?? 0} ms</span>
            </div>
          </div>
        </StaggerItem>

        <StaggerItem>
          <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider">
                Most Accessed
              </span>
              <div className="w-9 h-9 rounded-xl bg-amber-50 text-amber-600 flex items-center justify-center">
                <Flame className="w-4 h-4" />
              </div>
            </div>
            <div className="text-lg font-bold text-slate-900 mt-2 truncate">
              {topResources[0]?.cacheKey || 'OS_PYQ25'}
            </div>
            <div className="text-xs text-slate-500 mt-1">
              {topResources[0]?.accessCount ?? 0} student retrievals
            </div>
          </div>
        </StaggerItem>
      </StaggerContainer>

      {/* Main Two-Column Grid */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        {/* Left 2 cols: Today's Classes + Popular Resources */}
        <div className="xl:col-span-2 space-y-6">
          {/* Today's Classes Table */}
          <div className="bg-white rounded-2xl border border-slate-200 shadow-xs overflow-hidden">
            <div className="px-5 py-4 border-b border-slate-100 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Clock className="w-4 h-4 text-indigo-600" />
                <h2 className="font-bold text-slate-900 text-base">Today&apos;s Classes</h2>
              </div>
              <button
                onClick={() => onNavigate('timetable')}
                className="text-xs font-semibold text-indigo-600 hover:text-indigo-700 flex items-center gap-1 cursor-pointer"
              >
                Full Timetable
                <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-[#0B1221] text-slate-200 text-xs uppercase tracking-wider">
                  <tr>
                    <th className="px-5 py-3 font-semibold">Time</th>
                    <th className="px-5 py-3 font-semibold">Subject</th>
                    <th className="px-5 py-3 font-semibold">Room</th>
                    <th className="px-5 py-3 font-semibold">Faculty</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {mondayClasses.map((cls) => (
                    <tr key={cls.id} className="hover:bg-slate-50/80 transition-colors">
                      <td className="px-5 py-3.5 font-mono text-xs text-slate-600 whitespace-nowrap">
                        {cls.time}
                      </td>
                      <td className="px-5 py-3.5">
                        <div className="font-semibold text-slate-900">{cls.subject}</div>
                        <div className="text-xs text-slate-400">
                          {cls.subjectCode} · {cls.type}
                        </div>
                      </td>
                      <td className="px-5 py-3.5 text-xs font-medium text-slate-600 whitespace-nowrap">
                        {cls.room}
                      </td>
                      <td className="px-5 py-3.5 text-xs text-slate-600 whitespace-nowrap">
                        {cls.faculty}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Popular / Hot Resources */}
          <div className="bg-white rounded-2xl border border-slate-200 shadow-xs p-5">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h2 className="font-bold text-slate-900 text-base">
                  Popular Academic Materials
                </h2>
                <p className="text-xs text-slate-500">
                  Click any material to view PDF &amp; trigger a live{' '}
                  <span className="font-mono font-semibold">{cacheStats?.policy}</span> cache event
                </p>
              </div>
              <button
                onClick={() => onNavigate('resources')}
                className="text-xs font-semibold text-indigo-600 hover:text-indigo-700 flex items-center gap-1 cursor-pointer"
              >
                View All
                <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {topResources.map((res) => {
                const isHot = cachedKeys.has(res.cacheKey);
                return (
                  <button
                    key={res.id}
                    onClick={() => onOpenResource(res)}
                    className="text-left p-3.5 rounded-xl border border-slate-200 hover:border-indigo-300 hover:bg-indigo-50/30 transition-all flex items-start justify-between gap-3 cursor-pointer"
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5 mb-1">
                        <span className="text-[10px] font-mono font-semibold px-1.5 py-0.5 rounded bg-slate-100 text-slate-700">
                          {res.cacheKey}
                        </span>
                        {isHot && (
                          <span className="text-[10px] font-semibold px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-700">
                            CACHED
                          </span>
                        )}
                      </div>
                      <div className="font-semibold text-sm text-slate-900 line-clamp-1">
                        {res.title}
                      </div>
                      <div className="text-xs text-slate-500 mt-0.5">
                        {res.subjectCode} · {res.type} · {res.accessCount} accesses
                      </div>
                    </div>
                    <ArrowRight className="w-4 h-4 text-slate-400 shrink-0 mt-1" />
                  </button>
                );
              })}
            </div>
          </div>

          {/* Subject Categories + Recently Accessed */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div className="bg-white rounded-2xl border border-slate-200 shadow-xs p-5">
              <h2 className="font-bold text-slate-900 text-base mb-1">Subject Categories</h2>
              <p className="text-xs text-slate-500 mb-3.5">
                Jump straight to unit-wise notes and papers by subject
              </p>
              <div className="flex flex-wrap gap-2">
                {Object.entries(subjectCounts).map(([subj, count]) => (
                  <button
                    key={subj}
                    onClick={() => onSelectSubject?.(subj)}
                    className="px-3 py-1.5 rounded-xl bg-slate-100 hover:bg-indigo-50 border border-slate-200 hover:border-indigo-200 text-xs font-semibold text-slate-700 hover:text-indigo-700 transition-colors flex items-center gap-1.5 cursor-pointer"
                  >
                    <span>{subj}</span>
                    <span className="px-1.5 py-0.2 rounded-md bg-white text-slate-500 font-mono text-[10px]">
                      {count}
                    </span>
                  </button>
                ))}
              </div>
            </div>

            <div className="bg-white rounded-2xl border border-slate-200 shadow-xs p-5">
              <h2 className="font-bold text-slate-900 text-base mb-1">Recently Accessed</h2>
              <p className="text-xs text-slate-500 mb-3.5">
                Latest requests routed through the active cache engine
              </p>
              <div className="space-y-2">
                {recentLogs.length === 0 ? (
                  <div className="text-xs text-slate-400">No accesses recorded yet.</div>
                ) : (
                  recentLogs.map((log) => {
                    const matchedRes = resourceByKey[log.key];
                    return (
                      <button
                        key={log.step}
                        onClick={() => matchedRes && onOpenResource(matchedRes)}
                        className="w-full text-left px-3 py-2 rounded-xl bg-slate-50 hover:bg-indigo-50/40 border border-slate-100 flex items-center justify-between gap-2 text-xs transition-colors cursor-pointer"
                      >
                        <span className="font-mono font-semibold text-slate-800 truncate">
                          {log.key}
                        </span>
                        <span
                          className={`px-2 py-0.5 rounded font-mono text-[10px] font-bold shrink-0 ${
                            log.status === 'HIT'
                              ? 'bg-emerald-100 text-emerald-700'
                              : 'bg-amber-100 text-amber-800'
                          }`}
                        >
                          {log.status}
                        </span>
                      </button>
                    );
                  })
                )}
              </div>
            </div>
          </div>
        </div>

        {/* Right Column: Academic Calendar + Announcements */}
        <div className="space-y-6">
          {/* Academic Calendar Card */}
          <div className="bg-gradient-to-br from-indigo-700 to-blue-800 text-white rounded-2xl p-5 shadow-md">
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2">
                <Calendar className="w-4 h-4 text-indigo-200" />
                <h2 className="font-bold text-base">Academic Milestones</h2>
              </div>
              <span className="text-[11px] font-mono bg-white/15 px-2 py-0.5 rounded-md">
                Dec 2026
              </span>
            </div>

            <div className="space-y-3 text-xs">
              <div className="p-3 rounded-xl bg-white/10 border border-white/10">
                <div className="font-semibold text-white">Phase 2 Project Expo</div>
                <div className="text-indigo-200 mt-0.5">
                  CachePolicyAnalyzer Demo &amp; Benchmarks
                </div>
              </div>
              <div className="p-3 rounded-xl bg-white/10 border border-white/10">
                <div className="font-semibold text-white">Lab Internal Evaluations</div>
                <div className="text-indigo-200 mt-0.5">
                  Java &amp; DBMS Practical Assessments
                </div>
              </div>
              <div className="p-3 rounded-xl bg-white/10 border border-white/10">
                <div className="font-semibold text-white">End-Semester Question Bank</div>
                <div className="text-indigo-200 mt-0.5">
                  All previous papers live in Library
                </div>
              </div>
            </div>
          </div>

          {/* Announcements Panel */}
          <div className="bg-white rounded-2xl border border-slate-200 shadow-xs p-5">
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2">
                <Bell className="w-4 h-4 text-indigo-600" />
                <h2 className="font-bold text-slate-900 text-base">Announcements</h2>
              </div>
              <button
                onClick={() => onNavigate('announcements')}
                className="text-xs font-semibold text-indigo-600 hover:text-indigo-700 cursor-pointer"
              >
                View All
              </button>
            </div>

            <div className="space-y-3">
              {announcements.slice(0, 3).map((ann) => (
                <div
                  key={ann.id}
                  className="p-3.5 rounded-xl bg-slate-50 border border-slate-100 hover:border-slate-200 transition-colors"
                >
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <span
                      className={`text-[10px] font-bold uppercase px-2 py-0.5 rounded-md ${
                        ann.priority === 'high'
                          ? 'bg-rose-100 text-rose-700'
                          : 'bg-indigo-100 text-indigo-700'
                      }`}
                    >
                      {ann.category}
                    </span>
                    <span className="text-[11px] text-slate-400 font-mono">{ann.date}</span>
                  </div>
                  <div className="font-semibold text-xs text-slate-900">{ann.title}</div>
                  <p className="text-xs text-slate-500 mt-1 line-clamp-2">{ann.summary}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

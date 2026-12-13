import { motion } from 'framer-motion';
import {
  LayoutDashboard,
  BookOpen,
  CalendarDays,
  Megaphone,
  Cpu,
  GitCompareArrows,
  BarChart3,
  GraduationCap,
  X,
  Database,
} from 'lucide-react';

const PORTAL_NAV = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'resources', label: 'Academic Library', icon: BookOpen },
  { id: 'timetable', label: 'Timetable', icon: CalendarDays },
  { id: 'announcements', label: 'Announcements', icon: Megaphone },
];

const CACHE_NAV = [
  { id: 'cache-intelligence', label: 'Cache Intelligence', icon: Cpu, badge: 'LIVE' },
  { id: 'comparison', label: 'Policy Comparison', icon: GitCompareArrows },
  { id: 'benchmarks', label: 'Benchmark Results', icon: BarChart3 },
];

export default function Sidebar({
  activeTab,
  onSelectTab,
  mobileOpen,
  onCloseMobile,
  cacheStats,
  onOpenBackendModal,
  backendMode,
}) {
  const renderNavButton = (item) => {
    const Icon = item.icon;
    const isActive = activeTab === item.id;
    return (
      <button
        key={item.id}
        onClick={() => {
          onSelectTab(item.id);
          onCloseMobile?.();
        }}
        className={`relative w-full flex items-center justify-between px-3.5 py-2.5 rounded-xl text-sm font-medium transition-colors cursor-pointer ${
          isActive
            ? 'text-white'
            : 'text-slate-400 hover:text-slate-100 hover:bg-white/5'
        }`}
      >
        {isActive && (
          <motion.div
            layoutId="sidebarActivePill"
            transition={{ type: 'spring', stiffness: 420, damping: 32 }}
            className="absolute inset-0 bg-gradient-to-r from-indigo-600 to-blue-600 rounded-xl shadow-lg shadow-indigo-950/50"
          />
        )}
        <span className="relative z-10 flex items-center gap-3">
          <Icon className="w-4 h-4 shrink-0" />
          <span>{item.label}</span>
        </span>
        {item.badge && (
          <span
            className={`relative z-10 text-[10px] font-semibold px-1.5 py-0.5 rounded-md tracking-wide ${
              isActive
                ? 'bg-white/20 text-white'
                : 'bg-emerald-500/15 text-emerald-400 border border-emerald-500/20'
            }`}
          >
            {item.badge}
          </span>
        )}
      </button>
    );
  };

  const sidebarContent = (
    <div className="flex flex-col h-full bg-[#0B1221] text-slate-200 border-r border-slate-800/80 select-none">
      {/* Brand Header */}
      <div className="flex items-center justify-between px-5 py-5 border-b border-slate-800/80">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-indigo-500 to-blue-600 flex items-center justify-center shadow-lg shadow-indigo-600/30">
            <GraduationCap className="w-5 h-5 text-white" />
          </div>
          <div>
            <div className="font-bold text-base tracking-tight text-white leading-tight">
              CampusHub
            </div>
            <div className="text-[11px] text-slate-400 font-medium">
              Smart Resource & Cache UI
            </div>
          </div>
        </div>
        {mobileOpen && (
          <button
            onClick={onCloseMobile}
            className="lg:hidden p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-white/10"
            aria-label="Close navigation"
          >
            <X className="w-5 h-5" />
          </button>
        )}
      </div>

      {/* Navigation Sections */}
      <div className="flex-1 overflow-y-auto px-3 py-5 space-y-6">
        <div>
          <div className="px-3 mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
            Student Portal
          </div>
          <nav className="space-y-1">{PORTAL_NAV.map(renderNavButton)}</nav>
        </div>

        <div>
          <div className="px-3 mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
            CachePolicyAnalyzer
          </div>
          <nav className="space-y-1">{CACHE_NAV.map(renderNavButton)}</nav>
        </div>
      </div>

      {/* Live Engine Status Footer Card */}
      <div className="p-3.5 border-t border-slate-800/80 space-y-2.5">
        <div className="rounded-xl bg-slate-900/90 border border-slate-800 p-3">
          <div className="flex items-center justify-between mb-2">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Active Engine
            </span>
            <span className="px-2 py-0.5 rounded-md text-[11px] font-bold bg-indigo-500/20 text-indigo-300 border border-indigo-500/30 font-mono">
              {cacheStats?.policy || 'LRU'}
            </span>
          </div>
          <div className="grid grid-cols-2 gap-2 text-xs">
            <div className="bg-slate-950/60 rounded-lg px-2.5 py-1.5">
              <div className="text-slate-500 text-[10px]">Hit Rate</div>
              <div className="font-semibold text-emerald-400 font-mono">
                {cacheStats?.hitRate ?? 0}%
              </div>
            </div>
            <div className="bg-slate-950/60 rounded-lg px-2.5 py-1.5">
              <div className="text-slate-500 text-[10px]">Slots Used</div>
              <div className="font-semibold text-slate-200 font-mono">
                {cacheStats?.entries?.length ?? 0}/{cacheStats?.capacity ?? 4}
              </div>
            </div>
          </div>
        </div>

        <button
          onClick={onOpenBackendModal}
          className="w-full flex items-center justify-between px-3 py-2 rounded-xl bg-slate-900/70 hover:bg-slate-800/80 border border-slate-800 text-xs transition-colors cursor-pointer"
        >
          <span className="flex items-center gap-2 text-slate-300 font-medium">
            <Database className="w-3.5 h-3.5 text-indigo-400" />
            <span>{backendMode === 'live' ? 'FastAPI Connected' : 'Preview Adapter'}</span>
          </span>
          <span
            className={`w-2 h-2 rounded-full ${
              backendMode === 'live' ? 'bg-emerald-400' : 'bg-amber-400'
            }`}
          />
        </button>
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block w-64 shrink-0 h-screen sticky top-0">
        {sidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-slate-950/60 backdrop-blur-xs"
            onClick={onCloseMobile}
          />
          <motion.div
            initial={{ x: -260 }}
            animate={{ x: 0 }}
            exit={{ x: -260 }}
            transition={{ type: 'spring', stiffness: 360, damping: 32 }}
            className="relative w-68 max-w-[82vw] h-full z-10"
          >
            {sidebarContent}
          </motion.div>
        </div>
      )}
    </>
  );
}

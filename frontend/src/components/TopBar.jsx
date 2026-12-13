import { Menu, Search, Plus, Activity, Server } from 'lucide-react';

export default function TopBar({
  onOpenMobileNav,
  searchQuery,
  onSearchChange,
  onOpenUpload,
  cacheStats,
  onNavigateTab,
  backendMode,
  onOpenBackendModal,
}) {
  return (
    <header className="sticky top-0 z-30 bg-white/85 backdrop-blur-md border-b border-slate-200/80">
      <div className="px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-3">
        {/* Left: Mobile Menu + Global Search */}
        <div className="flex items-center gap-3 flex-1 max-w-xl">
          <button
            onClick={onOpenMobileNav}
            className="lg:hidden p-2 rounded-xl border border-slate-200 text-slate-600 hover:bg-slate-100"
            aria-label="Open menu"
          >
            <Menu className="w-5 h-5" />
          </button>

          <div className="relative flex-1">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder="Search CN notes, OS papers, cache keys (e.g. CN_UNIT1)..."
              className="w-full pl-10 pr-4 py-2 bg-slate-100/80 hover:bg-slate-100 focus:bg-white border border-slate-200/80 focus:border-indigo-500 rounded-xl text-sm text-slate-800 placeholder:text-slate-400 outline-none transition-all"
            />
          </div>
        </div>

        {/* Right: Quick Cache Telemetry + Backend Pill + Upload CTA */}
        <div className="flex items-center gap-2.5">
          <button
            onClick={() => onNavigateTab('cache-intelligence')}
            title="Inspect live cache intelligence"
            className="hidden md:flex items-center gap-2 px-3 py-1.5 rounded-xl bg-slate-100 hover:bg-indigo-50 border border-slate-200 hover:border-indigo-200 text-xs font-medium text-slate-700 transition-colors cursor-pointer"
          >
            <Activity className="w-3.5 h-3.5 text-indigo-600" />
            <span className="font-mono font-semibold text-indigo-700">
              {cacheStats?.policy || 'LRU'}
            </span>
            <span className="text-slate-400">·</span>
            <span>
              Hit Rate:{' '}
              <strong className="text-emerald-600 font-mono">
                {cacheStats?.hitRate ?? 0}%
              </strong>
            </span>
          </button>

          <button
            onClick={onOpenBackendModal}
            className={`hidden sm:flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-medium border transition-colors cursor-pointer ${
              backendMode === 'live'
                ? 'bg-emerald-50 text-emerald-700 border-emerald-200 hover:bg-emerald-100'
                : 'bg-amber-50 text-amber-800 border-amber-200 hover:bg-amber-100'
            }`}
          >
            <Server className="w-3.5 h-3.5" />
            <span>{backendMode === 'live' ? 'FastAPI Live' : 'Preview Mode'}</span>
          </button>

          <button
            onClick={onOpenUpload}
            className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 active:scale-[0.98] text-white text-sm font-semibold shadow-sm shadow-indigo-600/20 transition-all cursor-pointer"
          >
            <Plus className="w-4 h-4" />
            <span className="hidden sm:inline">Upload Resource</span>
            <span className="sm:hidden">Upload</span>
          </button>
        </div>
      </div>
    </header>
  );
}

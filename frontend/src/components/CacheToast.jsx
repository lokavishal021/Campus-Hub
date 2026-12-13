import { motion, AnimatePresence } from 'framer-motion';
import { Zap, Database, ArrowRight } from 'lucide-react';

export default function CacheToast({ event, onInspect }) {
  return (
    <AnimatePresence>
      {event && (
        <motion.div
          key={event.step}
          initial={{ opacity: 0, y: 24, scale: 0.95 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          exit={{ opacity: 0, y: 16, scale: 0.95 }}
          transition={{ type: 'spring', stiffness: 420, damping: 30 }}
          className="fixed bottom-5 right-5 z-40 max-w-sm bg-slate-900 text-white rounded-2xl shadow-2xl border border-slate-700/80 p-3.5 flex items-center gap-3"
        >
          <div
            className={`w-9 h-9 rounded-xl flex items-center justify-center shrink-0 ${
              event.status === 'HIT'
                ? 'bg-emerald-500/20 text-emerald-400'
                : 'bg-amber-500/20 text-amber-400'
            }`}
          >
            {event.status === 'HIT' ? (
              <Zap className="w-4 h-4" />
            ) : (
              <Database className="w-4 h-4" />
            )}
          </div>

          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-2 text-xs">
              <span
                className={`font-bold font-mono ${
                  event.status === 'HIT' ? 'text-emerald-400' : 'text-amber-400'
                }`}
              >
                {event.policy} · {event.status}
              </span>
              <span className="text-slate-400 font-mono">{event.latencyMs}ms</span>
            </div>
            <div className="text-xs text-slate-200 truncate font-mono mt-0.5">
              {event.key}
              {event.evictedKey && (
                <span className="text-rose-400"> · evicted {event.evictedKey}</span>
              )}
            </div>
          </div>

          <button
            onClick={onInspect}
            className="px-2.5 py-1.5 rounded-lg bg-white/10 hover:bg-white/20 text-[11px] font-semibold flex items-center gap-1 shrink-0 cursor-pointer"
          >
            Inspect
            <ArrowRight className="w-3 h-3" />
          </button>
        </motion.div>
      )}
    </AnimatePresence>
  );
}

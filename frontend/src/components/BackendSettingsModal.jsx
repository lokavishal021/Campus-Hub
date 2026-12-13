import { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { X, Server, CheckCircle2, AlertCircle, RefreshCw, Code2 } from 'lucide-react';
import { api } from '../services/api';

export default function BackendSettingsModal({ isOpen, onClose, onConfigUpdated }) {
  const initial = api.getConfig();
  const [baseUrl, setBaseUrl] = useState(initial.baseUrl);
  const [mode, setMode] = useState(initial.mode);
  const [status, setStatus] = useState(null); // null | 'checking' | 'ok' | 'fail'

  const handleTest = async () => {
    setStatus('checking');
    api.setConfig({ baseUrl, mode });
    const ok = await api.checkBackendHealth();
    setStatus(ok ? 'ok' : 'fail');
  };

  const handleSave = (nextMode) => {
    const finalMode = nextMode || mode;
    api.setConfig({ baseUrl, mode: finalMode });
    setMode(finalMode);
    onConfigUpdated?.();
    onClose();
  };

  return (
    <AnimatePresence>
      {isOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="fixed inset-0 bg-slate-950/50 backdrop-blur-xs"
          />

          <motion.div
            initial={{ opacity: 0, scale: 0.96, y: 10 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.96, y: 10 }}
            className="relative z-10 w-full max-w-lg bg-white rounded-2xl shadow-2xl border border-slate-200 overflow-hidden"
          >
            <div className="flex items-center justify-between px-6 py-4 border-b border-slate-100">
              <div className="flex items-center gap-2.5">
                <div className="w-9 h-9 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center">
                  <Server className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="font-bold text-slate-900 text-base">
                    Backend Integration Settings
                  </h3>
                  <p className="text-xs text-slate-500">
                    Connect teammate FastAPI + MongoDB + Python Cache Engine
                  </p>
                </div>
              </div>
              <button
                onClick={onClose}
                className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100 cursor-pointer"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-6 space-y-5">
              {/* Mode selector */}
              <div className="grid grid-cols-2 gap-3">
                <button
                  type="button"
                  onClick={() => setMode('preview')}
                  className={`p-3.5 rounded-xl border text-left transition-all cursor-pointer ${
                    mode === 'preview'
                      ? 'border-amber-400 bg-amber-50/70 ring-2 ring-amber-400/20'
                      : 'border-slate-200 hover:border-slate-300'
                  }`}
                >
                  <div className="font-semibold text-sm text-slate-900">
                    Frontend Preview Mode
                  </div>
                  <div className="text-xs text-slate-500 mt-1">
                    Uses local JS cache adapter & sample academic catalog for UI demos.
                  </div>
                </button>

                <button
                  type="button"
                  onClick={() => setMode('live')}
                  className={`p-3.5 rounded-xl border text-left transition-all cursor-pointer ${
                    mode === 'live'
                      ? 'border-emerald-500 bg-emerald-50/70 ring-2 ring-emerald-500/20'
                      : 'border-slate-200 hover:border-slate-300'
                  }`}
                >
                  <div className="font-semibold text-sm text-slate-900">
                    Live FastAPI Backend
                  </div>
                  <div className="text-xs text-slate-500 mt-1">
                    Routes all requests to Python FIFO/LRU/LFU engine + MongoDB.
                  </div>
                </button>
              </div>

              {/* URL Input */}
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                  FastAPI Base URL
                </label>
                <div className="flex gap-2">
                  <input
                    type="url"
                    value={baseUrl}
                    onChange={(e) => {
                      setBaseUrl(e.target.value);
                      setStatus(null);
                    }}
                    placeholder="http://localhost:8000"
                    className="flex-1 px-3.5 py-2 rounded-xl border border-slate-200 focus:border-indigo-500 outline-none text-sm font-mono text-slate-800"
                  />
                  <button
                    type="button"
                    onClick={handleTest}
                    disabled={status === 'checking'}
                    className="px-3.5 py-2 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold flex items-center gap-1.5 cursor-pointer disabled:opacity-60"
                  >
                    <RefreshCw className={`w-3.5 h-3.5 ${status === 'checking' ? 'animate-spin' : ''}`} />
                    Test
                  </button>
                </div>

                {status === 'ok' && (
                  <div className="mt-2 flex items-center gap-1.5 text-xs text-emerald-700 font-medium">
                    <CheckCircle2 className="w-4 h-4" />
                    Connected to FastAPI `/api/cache/stats` successfully!
                  </div>
                )}
                {status === 'fail' && (
                  <div className="mt-2 flex items-center gap-1.5 text-xs text-rose-600 font-medium">
                    <AlertCircle className="w-4 h-4" />
                    Could not reach {baseUrl}/api/cache/stats. Keep Preview Mode active until backend is running.
                  </div>
                )}
              </div>

              {/* Contract Hint */}
              <div className="rounded-xl bg-slate-50 border border-slate-200 p-3.5 text-xs text-slate-600 space-y-1">
                <div className="flex items-center gap-1.5 font-semibold text-slate-800">
                  <Code2 className="w-3.5 h-3.5 text-indigo-600" />
                  <span>Expected Backend Endpoints (see API_CONTRACT.md)</span>
                </div>
                <div className="font-mono text-[11px] text-slate-500 leading-relaxed">
                  GET /api/resources · GET /api/resources/:id · POST /api/resources ·
                  GET /api/cache/stats · POST /api/cache/policy · POST /api/cache/simulate ·
                  POST /api/benchmarks/run
                </div>
              </div>
            </div>

            <div className="px-6 py-4 bg-slate-50 border-t border-slate-100 flex justify-end gap-2.5">
              <button
                onClick={onClose}
                className="px-4 py-2 rounded-xl text-sm font-medium text-slate-600 hover:bg-slate-200/70 cursor-pointer"
              >
                Cancel
              </button>
              <button
                onClick={() => handleSave()}
                className="px-4 py-2 rounded-xl text-sm font-semibold bg-indigo-600 hover:bg-indigo-700 text-white cursor-pointer"
              >
                Apply Mode
              </button>
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}

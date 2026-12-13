import { motion, AnimatePresence } from 'framer-motion';
import {
  X,
  Download,
  Zap,
  Database,
  FileText,
  Clock,
  CheckCircle,
  BookOpen,
} from 'lucide-react';

export default function ResourceViewerModal({ resource, cacheEvent, onClose }) {
  const handleDownload = () => {
    if (!resource) return;
    if (resource.fileUrl) {
      const a = document.createElement('a');
      a.href = resource.fileUrl;
      a.download = resource.fileName || `${resource.cacheKey}.pdf`;
      a.click();
      return;
    }

    // Generate clean downloadable study summary sheet for preview catalog items
    const content = [
      `CAMPUSHUB ACADEMIC RESOURCE`,
      `===========================`,
      `Title: ${resource.title}`,
      `Subject: ${resource.subject} (${resource.subjectCode})`,
      `Semester: ${resource.semester} | Unit: ${resource.unit}`,
      `Type: ${resource.type} | Author: ${resource.author}`,
      `Cache Key: ${resource.cacheKey}`,
      ``,
      `Description:`,
      resource.description,
      ``,
      `Key Study Highlights:`,
      ...(resource.previewHighlights || []).map((h, i) => `${i + 1}. ${h}`),
    ].join('\n');

    const blob = new Blob([content], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${resource.cacheKey}_summary.txt`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <AnimatePresence>
      {resource && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="fixed inset-0 bg-slate-950/60 backdrop-blur-xs"
          />

          <motion.div
            initial={{ opacity: 0, scale: 0.96, y: 14 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.96, y: 14 }}
            transition={{ type: 'spring', stiffness: 360, damping: 28 }}
            className="relative z-10 w-full max-w-4xl bg-white rounded-2xl shadow-2xl border border-slate-200 overflow-hidden max-h-[90vh] flex flex-col"
          >
            {/* Header */}
            <div className="px-6 py-4 border-b border-slate-200 flex items-start justify-between gap-4 bg-slate-50/70">
              <div className="min-w-0">
                <div className="flex items-center gap-2 flex-wrap mb-1">
                  <span className="px-2 py-0.5 rounded-md bg-indigo-100 text-indigo-700 text-[11px] font-bold font-mono">
                    {resource.cacheKey}
                  </span>
                  <span className="px-2 py-0.5 rounded-md bg-slate-200/80 text-slate-700 text-[11px] font-semibold">
                    {resource.subjectCode} · {resource.semester}
                  </span>
                  <span className="px-2 py-0.5 rounded-md bg-slate-200/80 text-slate-700 text-[11px] font-semibold">
                    {resource.type}
                  </span>
                </div>
                <h2 className="text-lg font-bold text-slate-900 truncate">
                  {resource.title}
                </h2>
                <p className="text-xs text-slate-500 mt-0.5">
                  {resource.author} · {resource.fileSize} · {resource.pages} pages
                </p>
              </div>

              <div className="flex items-center gap-2 shrink-0">
                <button
                  onClick={handleDownload}
                  className="px-3.5 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold flex items-center gap-1.5 shadow-xs cursor-pointer"
                >
                  <Download className="w-3.5 h-3.5" />
                  Download
                </button>
                <button
                  onClick={onClose}
                  className="p-2 rounded-xl text-slate-400 hover:text-slate-700 hover:bg-slate-200/60 cursor-pointer"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>
            </div>

            {/* Live Cache Resolution Telemetry Banner */}
            {cacheEvent && (
              <div
                className={`px-6 py-2.5 border-b flex flex-wrap items-center justify-between gap-2 text-xs ${
                  cacheEvent.status === 'HIT'
                    ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
                    : 'bg-amber-50 border-amber-200 text-amber-900'
                }`}
              >
                <div className="flex items-center gap-2 font-medium">
                  {cacheEvent.status === 'HIT' ? (
                    <Zap className="w-4 h-4 text-emerald-600" />
                  ) : (
                    <Database className="w-4 h-4 text-amber-600" />
                  )}
                  <span>
                    <strong className="font-mono">CACHE {cacheEvent.status}</strong> via{' '}
                    <strong className="font-mono">{cacheEvent.policy}</strong> policy
                    {cacheEvent.status === 'HIT'
                      ? ' — served directly from memory without database fetch'
                      : ' — fetched from database & inserted into cache'}
                  </span>
                </div>
                <div className="flex items-center gap-3 font-mono text-[11px]">
                  {cacheEvent.evictedKey && (
                    <span className="px-2 py-0.5 rounded bg-rose-100 text-rose-700 font-semibold">
                      Evicted: {cacheEvent.evictedKey}
                    </span>
                  )}
                  <span className="flex items-center gap-1 opacity-80">
                    <Clock className="w-3 h-3" />
                    {cacheEvent.latencyMs} ms
                  </span>
                </div>
              </div>
            )}

            {/* Document Body */}
            <div className="flex-1 overflow-y-auto p-6 bg-slate-100/80">
              {resource.fileUrl && resource.fileType === 'PDF' ? (
                <iframe
                  src={resource.fileUrl}
                  title={resource.title}
                  className="w-full h-[58vh] rounded-xl border border-slate-300 bg-white"
                />
              ) : (
                <div className="max-w-2xl mx-auto bg-white rounded-2xl border border-slate-200 shadow-sm p-8 space-y-6">
                  <div className="flex items-center justify-between border-b border-slate-100 pb-4">
                    <div className="flex items-center gap-3">
                      <div className="w-11 h-11 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center">
                        <BookOpen className="w-5 h-5" />
                      </div>
                      <div>
                        <div className="text-xs font-semibold uppercase tracking-wider text-indigo-600">
                          {resource.subject}
                        </div>
                        <div className="font-bold text-slate-900">{resource.unit} Study Document</div>
                      </div>
                    </div>
                    <span className="px-2.5 py-1 rounded-lg bg-slate-100 text-slate-600 text-xs font-mono">
                      {resource.pages} Pages
                    </span>
                  </div>

                  <div>
                    <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
                      Overview
                    </h4>
                    <p className="text-sm text-slate-700 leading-relaxed">
                      {resource.description}
                    </p>
                  </div>

                  <div>
                    <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-3">
                      Key Sections Included in This PDF
                    </h4>
                    <div className="space-y-2.5">
                      {(resource.previewHighlights || []).map((item, idx) => (
                        <div
                          key={idx}
                          className="flex items-start gap-2.5 p-3 rounded-xl bg-slate-50 border border-slate-100 text-sm text-slate-700"
                        >
                          <CheckCircle className="w-4 h-4 text-emerald-500 mt-0.5 shrink-0" />
                          <span>{item}</span>
                        </div>
                      ))}
                    </div>
                  </div>

                  <div className="flex items-center justify-between pt-4 border-t border-slate-100 text-xs text-slate-400">
                    <span className="flex items-center gap-1.5">
                      <FileText className="w-3.5 h-3.5" />
                      Upload a local PDF via “+ Upload Resource” to render live PDF pages here
                    </span>
                    <div className="flex gap-1.5">
                      {(resource.tags || []).map((t) => (
                        <span
                          key={t}
                          className="px-2 py-0.5 rounded-md bg-slate-100 text-slate-600 font-medium"
                        >
                          #{t}
                        </span>
                      ))}
                    </div>
                  </div>
                </div>
              )}
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}

import { motion } from 'framer-motion';
import { Eye, Download, Sparkles, Flame, Pencil, Trash2 } from 'lucide-react';
import { downloadResourceFile, getResourceFileMeta } from '../utils/fileTypes';

const ACCENT_MAP = {
  indigo: 'from-indigo-50 to-blue-50 border-indigo-100',
  blue: 'from-sky-50 to-indigo-50 border-sky-100',
  violet: 'from-violet-50 to-purple-50 border-violet-100',
  emerald: 'from-emerald-50 to-teal-50 border-emerald-100',
  amber: 'from-amber-50 to-orange-50 border-amber-100',
  rose: 'from-rose-50 to-pink-50 border-rose-100',
  cyan: 'from-cyan-50 to-sky-50 border-cyan-100',
};

export default function ResourceCard({
  resource,
  isCached,
  onOpen,
  onEdit,
  onDelete,
  index = 0,
}) {
  const accentBg = ACCENT_MAP[resource.accent] || ACCENT_MAP.indigo;
  const fileMeta = getResourceFileMeta(resource);
  const FormatIcon = fileMeta.Icon;

  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.24, delay: Math.min(index * 0.03, 0.25) }}
      whileHover={{ y: -3 }}
      onClick={() => onOpen(resource)}
      className="group bg-white rounded-2xl border border-slate-200/90 hover:border-indigo-300 shadow-xs hover:shadow-lg hover:shadow-indigo-950/5 transition-all duration-200 overflow-hidden flex flex-col cursor-pointer"
    >
      {/* Document Thumbnail Preview (Notes Bay inspired) */}
      <div className={`relative h-36 bg-gradient-to-br ${accentBg} border-b p-3.5 overflow-hidden`}>
        {/* Mini simulated document sheet */}
        <div className="w-full h-full bg-white rounded-lg border border-slate-200/80 shadow-xs p-3 flex flex-col justify-between group-hover:scale-[1.02] transition-transform duration-200">
          <div>
            <div className="flex items-center justify-between gap-2 mb-2">
              <span className="text-[10px] font-bold text-slate-700 truncate">
                {resource.subjectCode} · {resource.unit}
              </span>
              <span className="text-[9px] font-mono text-slate-400">{resource.pages}p</span>
            </div>
            <div className="space-y-1.5">
              <div className="h-1.5 w-4/5 rounded-full bg-slate-200" />
              <div className="h-1.5 w-3/5 rounded-full bg-slate-100" />
              <div className="h-1.5 w-full rounded-full bg-slate-100" />
              <div className="h-1.5 w-2/3 rounded-full bg-slate-100" />
            </div>
          </div>
          <div className="flex items-center justify-between pt-1">
            <span className="text-[9px] font-mono px-1.5 py-0.5 rounded bg-slate-100 text-slate-600">
              {resource.cacheKey}
            </span>
            <span className="text-[9px] text-slate-400">{resource.fileSize}</span>
          </div>
        </div>

        {/* Top-left Format & Extension badge */}
        <span
          className={`absolute top-2.5 left-2.5 inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[10px] font-bold tracking-wide shadow-xs ${fileMeta.badgeClass}`}
        >
          <FormatIcon className="w-3 h-3" />
          {fileMeta.label}
          {fileMeta.extension && (
            <span className="opacity-85 font-mono lowercase">({fileMeta.extension})</span>
          )}
        </span>

        {/* Top-right In-Cache indicator */}
        {isCached && (
          <span
            title="Currently hot in active cache"
            className="absolute top-2.5 right-2.5 flex items-center gap-1 px-2 py-0.5 rounded-full bg-emerald-600 text-white text-[10px] font-semibold shadow-xs"
          >
            <Sparkles className="w-2.5 h-2.5" />
            CACHED
          </span>
        )}
      </div>

      {/* Card Content */}
      <div className="p-4 flex-1 flex flex-col justify-between gap-3">
        <div>
          <div className="flex items-center gap-1.5 mb-1.5 flex-wrap">
            <span className="px-2 py-0.5 rounded-md bg-indigo-50 text-indigo-700 text-[11px] font-semibold">
              {resource.type}
            </span>
            <span className="px-2 py-0.5 rounded-md bg-slate-100 text-slate-600 text-[11px] font-medium">
              {resource.semester}
            </span>
          </div>

          <h3 className="font-semibold text-sm text-slate-900 group-hover:text-indigo-600 transition-colors line-clamp-2 leading-snug">
            {resource.title}
          </h3>
          <p className="text-xs text-slate-500 mt-1 line-clamp-2">
            {resource.author} · {resource.uploadedAt}
          </p>
        </div>

        {/* Footer stats + action */}
        <div className="pt-2.5 border-t border-slate-100 flex items-center justify-between gap-2 text-xs text-slate-500">
          <div className="flex items-center gap-2.5 min-w-0">
            <span className="flex items-center gap-1 font-medium text-slate-600 shrink-0">
              <Flame className="w-3.5 h-3.5 text-amber-500" />
              {resource.accessCount} hits
            </span>
            <span className="hidden sm:flex items-center gap-1 truncate">
              <FormatIcon className="w-3.5 h-3.5 text-slate-400 shrink-0" />
              {resource.unit}
            </span>
          </div>

          <div className="flex items-center gap-1 shrink-0">
            <button
              type="button"
              title={`Download ${fileMeta.label}`}
              aria-label={`Download ${resource.title}`}
              onClick={(e) => {
                e.stopPropagation();
                downloadResourceFile(resource);
              }}
              className="p-1.5 rounded-lg text-slate-500 hover:text-emerald-600 hover:bg-emerald-50 transition-colors cursor-pointer"
            >
              <Download className="w-3.5 h-3.5" />
            </button>
            {onEdit && (
              <button
                type="button"
                title="Edit resource"
                aria-label={`Edit ${resource.title}`}
                onClick={(e) => {
                  e.stopPropagation();
                  onEdit(resource);
                }}
                className="p-1.5 rounded-lg text-slate-500 hover:text-indigo-600 hover:bg-indigo-50 transition-colors cursor-pointer"
              >
                <Pencil className="w-3.5 h-3.5" />
              </button>
            )}
            {onDelete && (
              <button
                type="button"
                title="Delete resource"
                aria-label={`Delete ${resource.title}`}
                onClick={(e) => {
                  e.stopPropagation();
                  onDelete(resource);
                }}
                className="p-1.5 rounded-lg text-slate-500 hover:text-rose-600 hover:bg-rose-50 transition-colors cursor-pointer"
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            )}
            <span className="inline-flex items-center gap-1 text-indigo-600 font-semibold group-hover:translate-x-0.5 transition-transform pl-1">
              <Eye className="w-3.5 h-3.5" />
              Open
            </span>
          </div>
        </div>
      </div>
    </motion.div>
  );
}

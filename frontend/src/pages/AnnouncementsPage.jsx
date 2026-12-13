import { useState } from 'react';
import { motion } from 'framer-motion';
import { Megaphone, AlertTriangle, Info, Calendar } from 'lucide-react';

export default function AnnouncementsPage({ announcements }) {
  const [category, setCategory] = useState('All');
  const categories = ['All', 'Exams', 'Academic', 'Lab', 'Resources'];

  const visible =
    category === 'All'
      ? announcements
      : announcements.filter((a) => a.category === category);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 tracking-tight">
          Campus Announcements
        </h1>
        <p className="text-sm text-slate-500 mt-0.5">
          Important exam notices, lab evaluation schedules, and newly uploaded material alerts.
        </p>
      </div>

      <div className="flex flex-wrap gap-2">
        {categories.map((cat) => (
          <button
            key={cat}
            onClick={() => setCategory(cat)}
            className={`px-3.5 py-1.5 rounded-xl text-xs font-semibold transition-colors cursor-pointer ${
              category === cat
                ? 'bg-indigo-600 text-white'
                : 'bg-white border border-slate-200 text-slate-600 hover:bg-slate-50'
            }`}
          >
            {cat}
          </button>
        ))}
      </div>

      <div className="space-y-3.5">
        {visible.map((ann, idx) => (
          <motion.div
            key={ann.id}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: idx * 0.04 }}
            className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs flex flex-col sm:flex-row sm:items-start gap-4"
          >
            <div
              className={`w-10 h-10 rounded-xl flex items-center justify-center shrink-0 ${
                ann.priority === 'high'
                  ? 'bg-rose-50 text-rose-600'
                  : ann.priority === 'medium'
                  ? 'bg-amber-50 text-amber-600'
                  : 'bg-indigo-50 text-indigo-600'
              }`}
            >
              {ann.priority === 'high' ? (
                <AlertTriangle className="w-5 h-5" />
              ) : ann.priority === 'medium' ? (
                <Megaphone className="w-5 h-5" />
              ) : (
                <Info className="w-5 h-5" />
              )}
            </div>

            <div className="flex-1 min-w-0">
              <div className="flex flex-wrap items-center justify-between gap-2 mb-1">
                <div className="flex items-center gap-2">
                  <span className="px-2 py-0.5 rounded-md bg-slate-100 text-slate-700 text-[11px] font-semibold">
                    {ann.category}
                  </span>
                  <span className="text-xs text-slate-400">by {ann.author}</span>
                </div>
                <span className="flex items-center gap-1 text-xs font-mono text-slate-400">
                  <Calendar className="w-3.5 h-3.5" />
                  {ann.date}
                </span>
              </div>

              <h3 className="font-bold text-base text-slate-900">{ann.title}</h3>
              <p className="text-sm text-slate-600 mt-1 leading-relaxed">{ann.summary}</p>
            </div>
          </motion.div>
        ))}
      </div>
    </div>
  );
}

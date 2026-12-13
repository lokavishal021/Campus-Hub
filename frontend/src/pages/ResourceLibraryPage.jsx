import { useEffect, useMemo, useState } from 'react';
import { motion } from 'framer-motion';
import { Filter, Plus, BookOpen, RotateCcw } from 'lucide-react';
import ResourceCard from '../components/ResourceCard';

export default function ResourceLibraryPage({
  resources,
  cacheStats,
  searchQuery,
  onSearchChange,
  initialSubject = 'All',
  onOpenResource,
  onOpenUpload,
  onEditResource,
  onDeleteResource,
}) {
  const [selectedSubject, setSelectedSubject] = useState(initialSubject);

  useEffect(() => {
    setSelectedSubject(initialSubject);
  }, [initialSubject]);
  const [selectedSemester, setSelectedSemester] = useState('All');
  const [selectedType, setSelectedType] = useState('All');
  const [selectedUnit, setSelectedUnit] = useState('All');
  const [sortBy, setSortBy] = useState('popular');

  const subjects = useMemo(() => {
    const unique = Array.from(new Set(resources.map((r) => r.subject)));
    return ['All', ...unique];
  }, [resources]);

  const semesters = useMemo(() => {
    const unique = Array.from(new Set(resources.map((r) => r.semester))).sort();
    return ['All', ...unique];
  }, [resources]);

  const types = ['All', 'Notes', 'Question Paper', 'Lab Manual', 'Assignment'];
  const units = ['All', 'Unit 1', 'Unit 2', 'Unit 3', 'Unit 4', 'Unit 5', 'Unit 6', 'All Units'];

  const cachedKeySet = useMemo(
    () => new Set((cacheStats?.entries || []).map((e) => e.key)),
    [cacheStats]
  );

  const filtered = useMemo(() => {
    const list = resources.filter((r) => {
      if (selectedSubject !== 'All' && r.subject !== selectedSubject) return false;
      if (selectedSemester !== 'All' && r.semester !== selectedSemester) return false;
      if (selectedType !== 'All' && r.type !== selectedType) return false;
      if (selectedUnit !== 'All' && r.unit !== selectedUnit) return false;
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase();
        const matches =
          r.title.toLowerCase().includes(q) ||
          r.subject.toLowerCase().includes(q) ||
          r.subjectCode.toLowerCase().includes(q) ||
          r.cacheKey.toLowerCase().includes(q) ||
          (r.tags || []).some((t) => t.toLowerCase().includes(q));
        if (!matches) return false;
      }
      return true;
    });

    if (sortBy === 'title') {
      return [...list].sort((a, b) => a.title.localeCompare(b.title));
    }
    if (sortBy === 'recent') {
      return [...list].sort((a, b) => (b.uploadedAt || '').localeCompare(a.uploadedAt || ''));
    }
    return [...list].sort((a, b) => (b.accessCount || 0) - (a.accessCount || 0));
  }, [resources, selectedSubject, selectedSemester, selectedType, selectedUnit, searchQuery, sortBy]);

  const resetFilters = () => {
    setSelectedSubject('All');
    setSelectedSemester('All');
    setSelectedType('All');
    setSelectedUnit('All');
    onSearchChange('');
  };

  return (
    <div className="space-y-6">
      {/* Header Row */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight">
            Academic Resource Library
          </h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Every document open/preview triggers a real cache lookup under{' '}
            <span className="font-mono font-semibold text-indigo-600">
              {cacheStats?.policy || 'LRU'}
            </span>
            . Green <span className="text-emerald-600 font-semibold">CACHED</span> cards are in RAM.
          </p>
        </div>

        <button
          onClick={onOpenUpload}
          className="self-start sm:self-auto px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold flex items-center gap-2 shadow-sm shadow-indigo-600/20 cursor-pointer"
        >
          <Plus className="w-4 h-4" />
          Upload PDF / Notes
        </button>
      </div>

      {/* Subject Tabs (Notes Bay inspired) */}
      <div className="flex items-center gap-2 overflow-x-auto pb-1">
        {subjects.map((sub) => {
          const active = selectedSubject === sub;
          return (
            <button
              key={sub}
              onClick={() => setSelectedSubject(sub)}
              className={`relative px-3.5 py-2 rounded-xl text-xs font-semibold whitespace-nowrap transition-colors cursor-pointer ${
                active
                  ? 'text-indigo-700'
                  : 'text-slate-600 hover:text-slate-900 hover:bg-slate-200/50'
              }`}
            >
              {active && (
                <motion.div
                  layoutId="librarySubjectTab"
                  transition={{ type: 'spring', stiffness: 420, damping: 32 }}
                  className="absolute inset-0 bg-indigo-50 border border-indigo-200 rounded-xl"
                />
              )}
              <span className="relative z-10">{sub === 'All' ? 'All Subjects' : sub}</span>
            </button>
          );
        })}
      </div>

      {/* Secondary Filter & Sort Bar */}
      <div className="bg-white rounded-2xl border border-slate-200 p-3.5 flex flex-wrap items-center justify-between gap-3 shadow-xs">
        <div className="flex flex-wrap items-center gap-2.5">
          <span className="flex items-center gap-1.5 text-xs font-semibold text-slate-500 mr-1">
            <Filter className="w-3.5 h-3.5" />
            Filters:
          </span>

          <select
            value={selectedType}
            onChange={(e) => setSelectedType(e.target.value)}
            className="px-3 py-1.5 rounded-xl border border-slate-200 text-xs font-medium bg-slate-50 hover:bg-white outline-none"
          >
            {types.map((t) => (
              <option key={t} value={t}>
                {t === 'All' ? 'All Types' : t}
              </option>
            ))}
          </select>

          <select
            value={selectedSemester}
            onChange={(e) => setSelectedSemester(e.target.value)}
            className="px-3 py-1.5 rounded-xl border border-slate-200 text-xs font-medium bg-slate-50 hover:bg-white outline-none"
          >
            {semesters.map((s) => (
              <option key={s} value={s}>
                {s === 'All' ? 'All Semesters' : s}
              </option>
            ))}
          </select>

          <select
            value={selectedUnit}
            onChange={(e) => setSelectedUnit(e.target.value)}
            className="px-3 py-1.5 rounded-xl border border-slate-200 text-xs font-medium bg-slate-50 hover:bg-white outline-none"
          >
            {units.map((u) => (
              <option key={u} value={u}>
                {u === 'All' ? 'All Units' : u}
              </option>
            ))}
          </select>

          {(selectedSubject !== 'All' ||
            selectedSemester !== 'All' ||
            selectedType !== 'All' ||
            selectedUnit !== 'All' ||
            searchQuery) && (
            <button
              onClick={resetFilters}
              className="px-2.5 py-1.5 rounded-xl text-xs font-semibold text-slate-500 hover:text-slate-800 hover:bg-slate-100 flex items-center gap-1 cursor-pointer"
            >
              <RotateCcw className="w-3 h-3" />
              Reset
            </button>
          )}
        </div>

        <div className="flex items-center gap-2 text-xs">
          <span className="text-slate-400 font-medium">
            {filtered.length} document{filtered.length === 1 ? '' : 's'}
          </span>
          <select
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
            className="px-3 py-1.5 rounded-xl border border-slate-200 text-xs font-semibold bg-white outline-none"
          >
            <option value="popular">Most Accessed</option>
            <option value="recent">Most Recent</option>
            <option value="title">A – Z</option>
          </select>
        </div>
      </div>

      {/* Document Card Grid */}
      {filtered.length === 0 ? (
        <div className="bg-white rounded-2xl border border-slate-200 p-12 text-center space-y-3">
          <div className="w-12 h-12 rounded-2xl bg-slate-100 text-slate-400 flex items-center justify-center mx-auto">
            <BookOpen className="w-6 h-6" />
          </div>
          <h3 className="font-bold text-slate-800">No matching resources found</h3>
          <p className="text-sm text-slate-500 max-w-md mx-auto">
            Try clearing your filters or upload a new PDF document directly to the library.
          </p>
          <button
            onClick={resetFilters}
            className="px-4 py-2 rounded-xl bg-indigo-600 text-white text-xs font-semibold cursor-pointer"
          >
            Clear Filters
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
          {filtered.map((resource, idx) => (
            <ResourceCard
              key={resource.id}
              resource={resource}
              index={idx}
              isCached={cachedKeySet.has(resource.cacheKey)}
              onOpen={onOpenResource}
              onEdit={onEditResource}
              onDelete={onDeleteResource}
            />
          ))}
        </div>
      )}
    </div>
  );
}

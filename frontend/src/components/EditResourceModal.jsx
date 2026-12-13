import { useEffect, useRef, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { X, UploadCloud, FileText, CheckCircle2, Tag, Save } from 'lucide-react';
import { api } from '../services/api';
import {
  FILE_ACCEPT_STRING,
  SUPPORTED_FORMATS_LABEL,
  validateSelectedFile,
} from '../utils/fileTypes';

const SUBJECT_OPTIONS = [
  { name: 'Computer Networks', code: 'CS401' },
  { name: 'Operating Systems', code: 'CS402' },
  { name: 'Database Management Systems', code: 'CS403' },
  { name: 'Artificial Intelligence', code: 'CS502' },
  { name: 'Data Structures', code: 'CS301' },
  { name: 'Java Programming', code: 'CS304' },
  { name: 'Algorithm Design', code: 'CS501' },
];

const SEMESTER_OPTIONS = ['Sem 1', 'Sem 2', 'Sem 3', 'Sem 4', 'Sem 5', 'Sem 6', 'Sem 7', 'Sem 8'];
const UNIT_OPTIONS = ['Unit 1', 'Unit 2', 'Unit 3', 'Unit 4', 'Unit 5', 'Unit 6', 'All Units'];
const TYPE_OPTIONS = ['Notes', 'Question Paper', 'Lab Manual', 'Assignment', 'Syllabus'];

export default function EditResourceModal({ resource, isOpen, onClose, onUpdated }) {
  const fileInputRef = useRef(null);
  const [file, setFile] = useState(null);
  const [dragActive, setDragActive] = useState(false);
  const [title, setTitle] = useState('');
  const [subject, setSubject] = useState('Computer Networks');
  const [subjectCode, setSubjectCode] = useState('CS401');
  const [semester, setSemester] = useState('Sem 4');
  const [unit, setUnit] = useState('Unit 1');
  const [type, setType] = useState('Notes');
  const [author, setAuthor] = useState('');
  const [tagsInput, setTagsInput] = useState('');
  const [description, setDescription] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!isOpen || !resource) return;
    setFile(null);
    setDragActive(false);
    setTitle(resource.title || '');
    setSubject(resource.subject || 'Computer Networks');
    setSubjectCode(resource.subjectCode || 'CS400');
    setSemester(resource.semester || 'Sem 4');
    setUnit(resource.unit || 'Unit 1');
    setType(resource.type || 'Notes');
    setAuthor(resource.author || '');
    setTagsInput(Array.isArray(resource.tags) ? resource.tags.join(', ') : '');
    setDescription(resource.description || '');
    setError('');
  }, [isOpen, resource]);

  const subjectChoices = SUBJECT_OPTIONS.some((s) => s.name === subject)
    ? SUBJECT_OPTIONS
    : [...SUBJECT_OPTIONS, { name: subject, code: subjectCode || 'CS400' }];

  const semesterChoices = SEMESTER_OPTIONS.includes(semester)
    ? SEMESTER_OPTIONS
    : [semester, ...SEMESTER_OPTIONS];

  const unitChoices = UNIT_OPTIONS.includes(unit) ? UNIT_OPTIONS : [...UNIT_OPTIONS, unit];
  const typeChoices = TYPE_OPTIONS.includes(type) ? TYPE_OPTIONS : [...TYPE_OPTIONS, type];

  const handleSubjectChange = (nextSubject) => {
    const prevKnown = SUBJECT_OPTIONS.find((s) => s.name === subject);
    const nextKnown = SUBJECT_OPTIONS.find((s) => s.name === nextSubject);
    setSubject(nextSubject);
    if (nextKnown && (!subjectCode.trim() || (prevKnown && subjectCode === prevKnown.code))) {
      setSubjectCode(nextKnown.code);
    }
  };

  const handleFilePick = (picked) => {
    if (!picked) return;
    const validationError = validateSelectedFile(picked);
    if (validationError) {
      setError(validationError);
      return;
    }
    setFile(picked);
    setError('');
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setDragActive(false);
    const dropped = e.dataTransfer.files?.[0];
    if (dropped) handleFilePick(dropped);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!resource) return;
    if (!title.trim()) {
      setError('Resource title is required.');
      return;
    }
    if (!subject.trim()) {
      setError('Subject is required.');
      return;
    }

    setSubmitting(true);
    setError('');

    try {
      const tags = tagsInput
        .split(',')
        .map((t) => t.trim())
        .filter(Boolean);

      const formData = new FormData();
      if (file) {
        formData.append('file', file);
      }
      formData.append('title', title.trim());
      formData.append('subject', subject.trim());
      formData.append('subjectCode', subjectCode.trim() || 'CS400');
      formData.append('semester', semester);
      formData.append('unit', unit);
      formData.append('type', type);
      formData.append('author', author.trim() || 'Student Contributor');
      formData.append('description', description.trim());
      formData.append('tags', JSON.stringify(tags));

      const res = await api.updateResource(resource.id || resource.cacheKey, formData);
      await onUpdated?.(res.resource);
      onClose();
    } catch (err) {
      setError(err.message || 'Failed to update resource.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AnimatePresence>
      {isOpen && resource && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="fixed inset-0 bg-slate-950/55 backdrop-blur-xs"
          />

          <motion.div
            initial={{ opacity: 0, scale: 0.96, y: 12 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.96, y: 12 }}
            transition={{ type: 'spring', stiffness: 360, damping: 28 }}
            className="relative z-10 w-full max-w-2xl bg-white rounded-2xl shadow-2xl border border-slate-200 overflow-hidden max-h-[92vh] flex flex-col"
          >
            {/* Header */}
            <div className="flex items-center justify-between px-6 py-4 border-b border-slate-100">
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <h2 className="text-lg font-bold text-slate-900">Edit Academic Resource</h2>
                  <span className="px-2 py-0.5 rounded-md bg-indigo-50 text-indigo-700 font-mono text-[11px] font-bold">
                    {resource.cacheKey}
                  </span>
                </div>
                <p className="text-xs text-slate-500">
                  Updates metadata in MongoDB, optionally replaces the file, and invalidates cached entries
                </p>
              </div>
              <button
                type="button"
                onClick={onClose}
                className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100 cursor-pointer"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleSubmit} className="overflow-y-auto p-6 space-y-4">
              {/* Optional PDF Replacement Dropzone */}
              <div
                onDragOver={(e) => {
                  e.preventDefault();
                  setDragActive(true);
                }}
                onDragLeave={() => setDragActive(false)}
                onDrop={handleDrop}
                onClick={() => fileInputRef.current?.click()}
                className={`border-2 border-dashed rounded-2xl p-4 text-center transition-all cursor-pointer ${
                  dragActive
                    ? 'border-indigo-500 bg-indigo-50/70'
                    : file
                    ? 'border-emerald-400 bg-emerald-50/50'
                    : 'border-slate-300 hover:border-indigo-400 hover:bg-slate-50'
                }`}
              >
                <input
                  ref={fileInputRef}
                  type="file"
                  accept={FILE_ACCEPT_STRING}
                  className="hidden"
                  onChange={(e) => handleFilePick(e.target.files?.[0])}
                />

                {file ? (
                  <div className="flex items-center justify-between gap-3 text-left">
                    <div className="flex items-center gap-3 min-w-0">
                      <div className="w-9 h-9 rounded-xl bg-emerald-100 text-emerald-700 flex items-center justify-center shrink-0">
                        <CheckCircle2 className="w-5 h-5" />
                      </div>
                      <div className="min-w-0">
                        <div className="font-semibold text-sm text-slate-900 truncate">
                          Replacement File: {file.name}
                        </div>
                        <div className="text-xs text-slate-500">
                          {(file.size / 1024).toFixed(1)} KB · Replaces current file on save
                        </div>
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        setFile(null);
                        if (fileInputRef.current) fileInputRef.current.value = '';
                      }}
                      className="px-2.5 py-1 rounded-lg bg-white border border-slate-200 text-xs font-medium text-slate-600 hover:bg-slate-100 shrink-0 cursor-pointer"
                    >
                      Keep Existing
                    </button>
                  </div>
                ) : (
                  <div className="flex flex-col items-center gap-1">
                    <div className="w-9 h-9 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center">
                      <UploadCloud className="w-4 h-4" />
                    </div>
                    <div className="text-xs font-semibold text-slate-800">
                      Optional: drop a replacement file here or <span className="text-indigo-600">browse</span>
                    </div>
                    <div className="text-[11px] text-slate-500 truncate max-w-full">
                      Current: {resource.fileName || (resource.fileUrl ? resource.fileUrl.split('/').pop() : 'Metadata-only record')}
                      {resource.fileSize ? ` (${resource.fileSize})` : ''} · Supports {SUPPORTED_FORMATS_LABEL}
                    </div>
                  </div>
                )}
              </div>

              {/* Metadata Grid */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className="sm:col-span-2">
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Resource Title *
                  </label>
                  <input
                    type="text"
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    placeholder="e.g. Computer Networks — Unit 3: Routing Algorithms"
                    className="w-full px-3.5 py-2 rounded-xl border border-slate-200 focus:border-indigo-500 outline-none text-sm"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Subject</label>
                  <select
                    value={subject}
                    onChange={(e) => handleSubjectChange(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 focus:border-indigo-500 outline-none text-sm bg-white"
                  >
                    {subjectChoices.map((s) => (
                      <option key={`${s.code}-${s.name}`} value={s.name}>
                        {s.code} — {s.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Subject Code
                  </label>
                  <input
                    type="text"
                    value={subjectCode}
                    onChange={(e) => setSubjectCode(e.target.value)}
                    placeholder="e.g. CS401"
                    className="w-full px-3.5 py-2 rounded-xl border border-slate-200 focus:border-indigo-500 outline-none text-sm font-mono"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Resource Type
                  </label>
                  <select
                    value={type}
                    onChange={(e) => setType(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 focus:border-indigo-500 outline-none text-sm bg-white"
                  >
                    {typeChoices.map((t) => (
                      <option key={t} value={t}>
                        {t}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Semester</label>
                  <select
                    value={semester}
                    onChange={(e) => setSemester(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 focus:border-indigo-500 outline-none text-sm bg-white"
                  >
                    {semesterChoices.map((s) => (
                      <option key={s} value={s}>
                        {s}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Unit</label>
                  <select
                    value={unit}
                    onChange={(e) => setUnit(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 focus:border-indigo-500 outline-none text-sm bg-white"
                  >
                    {unitChoices.map((u) => (
                      <option key={u} value={u}>
                        {u}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Faculty / Contributor
                  </label>
                  <input
                    type="text"
                    value={author}
                    onChange={(e) => setAuthor(e.target.value)}
                    placeholder="e.g. Prof. K. Sharma"
                    className="w-full px-3.5 py-2 rounded-xl border border-slate-200 focus:border-indigo-500 outline-none text-sm"
                  />
                </div>

                <div className="sm:col-span-2">
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Tags (comma separated)
                  </label>
                  <div className="relative">
                    <Tag className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                    <input
                      type="text"
                      value={tagsInput}
                      onChange={(e) => setTagsInput(e.target.value)}
                      placeholder="Dijkstra, OSPF, BGP"
                      className="w-full pl-8 pr-3 py-2 rounded-xl border border-slate-200 focus:border-indigo-500 outline-none text-sm"
                    />
                  </div>
                </div>

                <div className="sm:col-span-2">
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Description
                  </label>
                  <textarea
                    rows={2}
                    value={description}
                    onChange={(e) => setDescription(e.target.value)}
                    placeholder="Short summary of covered topics..."
                    className="w-full px-3.5 py-2 rounded-xl border border-slate-200 focus:border-indigo-500 outline-none text-sm resize-none"
                  />
                </div>
              </div>

              {error && (
                <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-700 font-medium">
                  {error}
                </div>
              )}

              <div className="pt-2 flex items-center justify-end gap-2.5 border-t border-slate-100">
                <button
                  type="button"
                  onClick={onClose}
                  disabled={submitting}
                  className="px-4 py-2 rounded-xl text-sm font-medium text-slate-600 hover:bg-slate-100 cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="px-5 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold flex items-center gap-2 shadow-sm shadow-indigo-600/20 disabled:opacity-60 cursor-pointer"
                >
                  {file ? <FileText className="w-4 h-4" /> : <Save className="w-4 h-4" />}
                  {submitting ? 'Saving...' : 'Save Changes'}
                </button>
              </div>
            </form>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}

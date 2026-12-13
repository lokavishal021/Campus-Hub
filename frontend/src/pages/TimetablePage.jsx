import { useState } from 'react';
import { motion } from 'framer-motion';
import { CalendarDays, MapPin, User, Clock } from 'lucide-react';

const DAYS = ['All Days', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'];

export default function TimetablePage({ classes }) {
  const [selectedDay, setSelectedDay] = useState('All Days');

  const visible =
    selectedDay === 'All Days'
      ? classes
      : classes.filter((c) => c.day === selectedDay);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight">
            Class Timetable
          </h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Weekly academic schedule with lecture halls, labs, and faculty details.
          </p>
        </div>
      </div>

      {/* Day Tabs */}
      <div className="flex items-center gap-2 overflow-x-auto pb-1">
        {DAYS.map((day) => {
          const active = selectedDay === day;
          return (
            <button
              key={day}
              onClick={() => setSelectedDay(day)}
              className={`relative px-4 py-2 rounded-xl text-xs font-semibold whitespace-nowrap transition-colors cursor-pointer ${
                active ? 'text-white' : 'text-slate-600 bg-white border border-slate-200 hover:bg-slate-50'
              }`}
            >
              {active && (
                <motion.div
                  layoutId="timetableDayPill"
                  transition={{ type: 'spring', stiffness: 420, damping: 32 }}
                  className="absolute inset-0 bg-indigo-600 rounded-xl shadow-xs"
                />
              )}
              <span className="relative z-10">{day}</span>
            </button>
          );
        })}
      </div>

      {/* Schedule Cards / Table */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {visible.map((cls, i) => (
          <motion.div
            key={cls.id}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: i * 0.03 }}
            className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs hover:border-indigo-300 transition-colors flex flex-col justify-between gap-4"
          >
            <div>
              <div className="flex items-center justify-between gap-2 mb-3">
                <span className="px-2.5 py-1 rounded-lg bg-slate-900 text-white text-xs font-semibold flex items-center gap-1.5">
                  <CalendarDays className="w-3.5 h-3.5 text-indigo-300" />
                  {cls.day}
                </span>
                <span
                  className={`px-2.5 py-0.5 rounded-md text-[11px] font-bold ${
                    cls.type === 'Lab'
                      ? 'bg-amber-100 text-amber-800'
                      : cls.type === 'Tutorial'
                      ? 'bg-emerald-100 text-emerald-700'
                      : 'bg-indigo-50 text-indigo-700'
                  }`}
                >
                  {cls.type}
                </span>
              </div>

              <div className="text-xs font-mono font-semibold text-indigo-600">
                {cls.subjectCode}
              </div>
              <h3 className="font-bold text-base text-slate-900 mt-0.5">{cls.subject}</h3>
            </div>

            <div className="space-y-1.5 pt-3 border-t border-slate-100 text-xs text-slate-600">
              <div className="flex items-center gap-2">
                <Clock className="w-3.5 h-3.5 text-slate-400" />
                <span className="font-mono">{cls.time}</span>
              </div>
              <div className="flex items-center gap-2">
                <MapPin className="w-3.5 h-3.5 text-slate-400" />
                <span>{cls.room}</span>
              </div>
              <div className="flex items-center gap-2">
                <User className="w-3.5 h-3.5 text-slate-400" />
                <span>{cls.faculty}</span>
              </div>
            </div>
          </motion.div>
        ))}
      </div>
    </div>
  );
}

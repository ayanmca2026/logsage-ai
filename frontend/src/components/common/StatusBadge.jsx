import React from 'react';

const STATUS_STYLES = {
  OPEN: 'bg-rose-500/15 text-rose-400 border-rose-500/30',
  INVESTIGATING: 'bg-amber-500/15 text-amber-400 border-amber-500/30',
  RESOLVED: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
  CLOSED: 'bg-slate-500/15 text-slate-400 border-slate-500/30',
};

export default function StatusBadge({ status }) {
  const key = (status || 'OPEN').toUpperCase();
  const cls = STATUS_STYLES[key] || STATUS_STYLES.OPEN;
  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${cls}`}>
      {key}
    </span>
  );
}

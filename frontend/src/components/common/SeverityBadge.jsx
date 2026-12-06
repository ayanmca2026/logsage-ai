import React from 'react';

const SEVERITY_STYLES = {
  CRITICAL: 'bg-rose-500/15 text-rose-400 border-rose-500/30 dark:text-rose-300',
  HIGH: 'bg-red-500/15 text-red-500 border-red-500/30 dark:text-red-300',
  ERROR: 'bg-red-500/15 text-red-500 border-red-500/30 dark:text-red-300',
  MEDIUM: 'bg-amber-500/15 text-amber-500 border-amber-500/30 dark:text-amber-300',
  WARNING: 'bg-amber-500/15 text-amber-500 border-amber-500/30 dark:text-amber-300',
  LOW: 'bg-blue-500/15 text-blue-500 border-blue-500/30 dark:text-blue-300',
  INFO: 'bg-sky-500/15 text-sky-600 border-sky-500/30 dark:text-sky-300',
  DEBUG: 'bg-violet-500/15 text-violet-500 border-violet-500/30 dark:text-violet-300',
  UNKNOWN: 'bg-slate-500/15 text-slate-500 border-slate-500/30 dark:text-slate-300',
};

export default function SeverityBadge({ severity }) {
  const key = (severity || 'UNKNOWN').toUpperCase();
  const cls = SEVERITY_STYLES[key] || SEVERITY_STYLES.UNKNOWN;
  return (
    <span className={`inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-semibold ${cls}`}>
      {key}
    </span>
  );
}

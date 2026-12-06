import React from 'react';
import SeverityBadge from '../common/SeverityBadge';

export default function LogTable({ logs, selectedLogId, onSelectLog }) {
  return (
    <div className="logsage-card overflow-hidden">
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-slate-200 text-left text-xs dark:divide-slate-800">
          <thead className="bg-slate-50 text-slate-500 dark:bg-slate-900/80 dark:text-slate-400">
            <tr>
              <th className="px-4 py-3 font-semibold">Line</th>
              <th className="px-4 py-3 font-semibold">Timestamp</th>
              <th className="px-4 py-3 font-semibold">Severity</th>
              <th className="px-4 py-3 font-semibold">Source</th>
              <th className="px-4 py-3 font-semibold">Message</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200 dark:divide-slate-800/70">
            {logs.map((entry) => {
              const isSelected = selectedLogId === entry.id;
              return (
                <tr
                  key={entry.id}
                  onClick={() => onSelectLog?.(entry)}
                  className={`${onSelectLog ? 'cursor-pointer' : ''} ${
                    isSelected
                      ? 'bg-blue-500/10 dark:bg-blue-500/15'
                      : 'hover:bg-slate-50/70 dark:hover:bg-slate-800/40'
                  }`}
                >
                  <td className="whitespace-nowrap px-4 py-2.5 font-mono text-slate-500 dark:text-slate-400">
                    #{entry.line_number}
                  </td>
                  <td className="whitespace-nowrap px-4 py-2.5 font-mono text-slate-600 dark:text-slate-300">
                    {entry.timestamp ? new Date(entry.timestamp).toLocaleString() : '—'}
                  </td>
                  <td className="whitespace-nowrap px-4 py-2.5">
                    <SeverityBadge severity={entry.severity} />
                  </td>
                  <td className="whitespace-nowrap px-4 py-2.5 text-slate-600 dark:text-slate-300">
                    {entry.source || entry.component || 'application'}
                  </td>
                  <td className="max-w-xl break-words px-4 py-2.5 font-mono text-slate-800 dark:text-slate-200">
                    {entry.message}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

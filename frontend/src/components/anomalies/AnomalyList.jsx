import React from 'react';
import { Activity } from 'lucide-react';
import SeverityBadge from '../common/SeverityBadge';

export default function AnomalyList({ anomalies }) {
  return (
    <div className="space-y-3">
      {anomalies.map((anom) => {
        const contributors = anom.contributing_features?.top_contributors || [];
        return (
          <div key={anom.id} className="logsage-card p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2.5">
                <div className="rounded-lg bg-violet-500/15 p-2 text-violet-400">
                  <Activity className="h-4 w-4" />
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-semibold">Anomaly #{anom.id}</span>
                    <SeverityBadge severity={anom.severity} />
                    <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[11px] text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                      {anom.model_name}
                    </span>
                  </div>
                  <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                    Detected: {new Date(anom.detected_at).toLocaleString()} | File #{anom.log_file_id}
                    {anom.log_entry_id ? ` | Log #${anom.log_entry_id}` : ''}
                  </p>
                </div>
              </div>
              <div className="text-right">
                <div className="text-xs text-slate-500 dark:text-slate-400">Anomaly Score</div>
                <div className="font-mono text-lg font-bold text-violet-400">
                  {Number(anom.anomaly_score).toFixed(3)}
                </div>
              </div>
            </div>

            {anom.summary && (
              <p className="mt-3 rounded-lg bg-slate-50 p-2.5 font-mono text-xs text-slate-700 dark:bg-slate-900/80 dark:text-slate-300">
                {anom.summary}
              </p>
            )}

            {contributors.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-2">
                {contributors.map((c) => (
                  <span
                    key={c.feature}
                    className="rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] dark:border-slate-700 dark:bg-slate-800/70"
                  >
                    <span className="font-semibold text-slate-700 dark:text-slate-200">{c.feature}:</span>{' '}
                    <span className="font-mono text-blue-500">{c.value}</span>{' '}
                    <span className="text-slate-500">(z={c.z_score})</span>
                  </span>
                ))}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}

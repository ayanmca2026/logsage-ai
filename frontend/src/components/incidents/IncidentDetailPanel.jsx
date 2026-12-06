import React from 'react';
import { BookOpen, CheckCircle2, Download, Loader2, Sparkles } from 'lucide-react';
import SeverityBadge from '../common/SeverityBadge';
import StatusBadge from '../common/StatusBadge';

const STATUS_OPTIONS = ['OPEN', 'INVESTIGATING', 'RESOLVED', 'CLOSED'];

export default function IncidentDetailPanel({
  incident,
  onStatusChange,
  onExplain,
  onDownloadPdf,
  updatingStatus,
  explaining,
  downloadingPdf,
}) {
  if (!incident) return null;

  const explanation = incident.ai_explanation;

  return (
    <div className="space-y-4">
      {/* Header card */}
      <div className="logsage-card p-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono text-xs text-slate-500 dark:text-slate-400">
                INC-{incident.id}
              </span>
              <SeverityBadge severity={incident.severity} />
              <StatusBadge status={incident.status} />
              <span className="text-xs text-slate-500 dark:text-slate-400">
                {incident.occurrence_count} occurrence(s)
              </span>
            </div>
            <h2 className="mt-2 text-lg font-bold text-slate-900 dark:text-slate-50">
              {incident.title}
            </h2>
            <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">{incident.description}</p>
            <div className="mt-3 flex flex-wrap gap-4 text-xs text-slate-500 dark:text-slate-400">
              <span>First: {new Date(incident.first_occurrence).toLocaleString()}</span>
              <span>Last: {new Date(incident.last_occurrence).toLocaleString()}</span>
              <span>Source: {incident.source || 'application'}</span>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <label htmlFor="incident-status-select" className="sr-only">
              Incident Status
            </label>
            <select
              id="incident-status-select"
              value={incident.status}
              disabled={updatingStatus}
              onChange={(e) => onStatusChange(incident.id, e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium dark:border-slate-700 dark:bg-slate-900"
            >
              {STATUS_OPTIONS.map((st) => (
                <option key={st} value={st}>
                  {st}
                </option>
              ))}
            </select>

            <button
              type="button"
              disabled={explaining}
              onClick={() => onExplain(incident.id)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-gradient-to-r from-blue-600 to-violet-600 px-3.5 py-2 text-xs font-semibold text-white hover:opacity-95 disabled:opacity-60"
            >
              {explaining ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Sparkles className="h-3.5 w-3.5" />
              )}
              <span>{explaining ? 'Analyzing...' : 'Generate AI Explanation'}</span>
            </button>

            <button
              type="button"
              disabled={downloadingPdf}
              onClick={() => onDownloadPdf(incident.id)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold hover:bg-slate-100 disabled:opacity-60 dark:border-slate-700 dark:hover:bg-slate-800"
            >
              <Download className="h-3.5 w-3.5" />
              <span>{downloadingPdf ? 'Exporting...' : 'Export PDF'}</span>
            </button>
          </div>
        </div>
      </div>

      {/* AI Explanation section */}
      <div className="logsage-card p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-violet-400" />
            <h3 className="text-sm font-semibold">AI Investigation &amp; RAG Explanation</h3>
          </div>
          {explanation && (
            <span className="rounded-full border border-violet-500/30 bg-violet-500/10 px-2.5 py-0.5 text-[11px] font-medium text-violet-400">
              {explanation.generation_mode === 'llm'
                ? `LLM (${explanation.model_used})`
                : 'Rule-based RAG Fallback'}
            </span>
          )}
        </div>

        {explanation ? (
          <div className="space-y-4 text-xs">
            <div>
              <h4 className="font-semibold text-slate-900 dark:text-slate-100">Incident Summary</h4>
              <p className="mt-1 leading-relaxed text-slate-600 dark:text-slate-300">
                {explanation.incident_summary}
              </p>
            </div>

            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
                <h4 className="font-semibold text-slate-900 dark:text-slate-100">
                  Possible Root Causes (Hypotheses)
                </h4>
                <ul className="mt-2 list-disc space-y-1 pl-4 text-slate-600 dark:text-slate-300">
                  {(explanation.possible_root_causes || []).map((c, idx) => (
                    <li key={idx}>{c}</li>
                  ))}
                </ul>
              </div>

              <div className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
                <h4 className="font-semibold text-slate-900 dark:text-slate-100">
                  Supporting Log Evidence
                </h4>
                <ul className="mt-2 space-y-1 font-mono text-[11px] text-slate-600 dark:text-slate-300">
                  {(explanation.supporting_log_evidence || []).map((ev, idx) => (
                    <li key={idx} className="truncate">
                      • {ev}
                    </li>
                  ))}
                </ul>
              </div>

              <div className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
                <h4 className="font-semibold text-slate-900 dark:text-slate-100">
                  Recommended Investigation Steps
                </h4>
                <ul className="mt-2 space-y-1.5 text-slate-600 dark:text-slate-300">
                  {(explanation.recommended_investigation_steps || []).map((step, idx) => (
                    <li key={idx} className="flex items-start gap-1.5">
                      <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-blue-500" />
                      <span>{step}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
                <h4 className="font-semibold text-slate-900 dark:text-slate-100">
                  Suggested Corrective Actions
                </h4>
                <ul className="mt-2 list-disc space-y-1 pl-4 text-slate-600 dark:text-slate-300">
                  {(explanation.suggested_corrective_actions || []).map((act, idx) => (
                    <li key={idx}>{act}</li>
                  ))}
                </ul>
              </div>
            </div>

            {(explanation.retrieved_documentation || []).length > 0 && (
              <div>
                <h4 className="mb-2 flex items-center gap-1.5 font-semibold text-slate-900 dark:text-slate-100">
                  <BookOpen className="h-3.5 w-3.5 text-blue-400" />
                  <span>Retrieved Knowledge Base Documentation</span>
                </h4>
                <div className="grid grid-cols-1 gap-2 md:grid-cols-3">
                  {explanation.retrieved_documentation.map((doc, idx) => (
                    <div
                      key={idx}
                      className="rounded-lg border border-slate-200 bg-slate-50 p-2.5 dark:border-slate-800 dark:bg-slate-900/70"
                    >
                      <div className="flex items-center justify-between gap-1">
                        <span className="truncate font-semibold text-blue-500">{doc.title}</span>
                        <span className="font-mono text-[10px] text-slate-400">
                          {Number(doc.score).toFixed(2)}
                        </span>
                      </div>
                      <p className="mt-1 line-clamp-3 text-[11px] text-slate-500 dark:text-slate-400">
                        {doc.excerpt}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <p className="rounded-lg bg-slate-100 px-3 py-2 text-[11px] text-slate-600 dark:bg-slate-900 dark:text-slate-400">
              {explanation.confidence_statement}
            </p>
          </div>
        ) : (
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Click <strong>Generate AI Explanation</strong> to retrieve relevant troubleshooting runbooks via FAISS and produce a structured root-cause investigation.
          </p>
        )}
      </div>

      {/* Associated Logs & Anomalies */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="logsage-card p-4">
          <h3 className="mb-2 text-sm font-semibold">
            Related Log Entries ({incident.related_logs?.length || 0})
          </h3>
          <div className="max-h-64 space-y-2 overflow-y-auto">
            {(incident.related_logs || []).length === 0 ? (
              <p className="text-xs text-slate-500">No individual log entries linked.</p>
            ) : (
              incident.related_logs.map((log) => (
                <div
                  key={log.id}
                  className="rounded-lg border border-slate-200 p-2.5 text-xs dark:border-slate-800"
                >
                  <div className="flex items-center justify-between">
                    <SeverityBadge severity={log.severity} />
                    <span className="font-mono text-[11px] text-slate-500">Line #{log.line_number}</span>
                  </div>
                  <p className="mt-1.5 font-mono text-[11px] text-slate-700 dark:text-slate-300">
                    {log.message}
                  </p>
                </div>
              ))
            )}
          </div>
        </div>

        <div className="logsage-card p-4">
          <h3 className="mb-2 text-sm font-semibold">
            Related ML Anomalies ({incident.related_anomalies?.length || 0})
          </h3>
          <div className="max-h-64 space-y-2 overflow-y-auto">
            {(incident.related_anomalies || []).length === 0 ? (
              <p className="text-xs text-slate-500">No ML anomaly records linked directly.</p>
            ) : (
              incident.related_anomalies.map((anom) => (
                <div
                  key={anom.id}
                  className="rounded-lg border border-slate-200 p-2.5 text-xs dark:border-slate-800"
                >
                  <div className="flex items-center justify-between">
                    <SeverityBadge severity={anom.severity} />
                    <span className="font-mono text-xs font-bold text-violet-400">
                      Score: {Number(anom.anomaly_score).toFixed(3)}
                    </span>
                  </div>
                  <p className="mt-1 text-[11px] text-slate-600 dark:text-slate-300">
                    {anom.summary || 'Anomalous time window detected by Isolation Forest.'}
                  </p>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

import React, { useCallback, useEffect, useState } from 'react';
import { Download, FilePlus, FileText, Loader2, RefreshCw } from 'lucide-react';
import { extractApiError, incidentsApi, reportsApi } from '../services/api';
import { EmptyState, ErrorBanner, LoadingSpinner } from '../components/common/StateBlocks';

function triggerDownload(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export default function Reports() {
  const [reports, setReports] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  // Quick generate
  const [incidents, setIncidents] = useState([]);
  const [selectedIncident, setSelectedIncident] = useState('');
  const [generating, setGenerating] = useState(false);
  const [genMsg, setGenMsg] = useState('');
  const [genErr, setGenErr] = useState('');

  // Per-row actions
  const [downloading, setDownloading] = useState(null);
  const [regenerating, setRegenerating] = useState(null);

  const fetchReports = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const data = await reportsApi.list();
      setReports(Array.isArray(data) ? data : data.items || []);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchReports();
  }, [fetchReports]);

  useEffect(() => {
    incidentsApi
      .list({ page: 1, page_size: 100 })
      .then((data) => setIncidents(data.items || []))
      .catch(() => {});
  }, []);

  const handleGenerate = async () => {
    if (!selectedIncident) return;
    setGenerating(true);
    setGenMsg('');
    setGenErr('');
    try {
      await reportsApi.generate(selectedIncident);
      setGenMsg('Report generated successfully.');
      fetchReports();
    } catch (err) {
      setGenErr(extractApiError(err, 'Report generation failed.'));
    } finally {
      setGenerating(false);
    }
  };

  const handleDownload = async (incidentId) => {
    setDownloading(incidentId);
    try {
      const blob = await reportsApi.downloadBlob(incidentId);
      triggerDownload(blob, `logsage_incident_${incidentId}_report.pdf`);
    } catch (err) {
      setError(extractApiError(err, 'Download failed.'));
    } finally {
      setDownloading(null);
    }
  };

  const handleRegenerate = async (incidentId) => {
    setRegenerating(incidentId);
    try {
      await reportsApi.generate(incidentId);
      fetchReports();
    } catch (err) {
      setError(extractApiError(err, 'Regeneration failed.'));
    } finally {
      setRegenerating(null);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900 dark:text-white">Reports</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Generated PDF investigation reports for incidents
        </p>
      </div>

      {/* Quick Generate */}
      <div className="logsage-card p-4">
        <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-white">
          <FilePlus className="h-4 w-4 text-blue-500" />
          Generate New Report
        </h2>
        <div className="flex flex-wrap items-end gap-3">
          <div className="min-w-[220px] flex-1">
            <label
              htmlFor="report-incident-select"
              className="mb-1 block text-[11px] font-medium text-slate-500 dark:text-slate-400"
            >
              Select Incident
            </label>
            <select
              id="report-incident-select"
              value={selectedIncident}
              onChange={(e) => setSelectedIncident(e.target.value)}
              className="logsage-input py-1.5 text-xs"
            >
              <option value="">— Select an incident —</option>
              {incidents.map((inc) => (
                <option key={inc.id} value={inc.id}>
                  INC-{inc.id}: {inc.title}
                </option>
              ))}
            </select>
          </div>
          <button
            type="button"
            onClick={handleGenerate}
            disabled={generating || !selectedIncident}
            className="inline-flex items-center gap-1.5 rounded-lg bg-gradient-to-r from-blue-600 to-violet-600 px-4 py-[7px] text-xs font-semibold text-white hover:opacity-95 disabled:opacity-60"
          >
            {generating ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <FileText className="h-3.5 w-3.5" />}
            {generating ? 'Generating...' : 'Generate Report'}
          </button>
        </div>
        {genMsg && <p className="mt-2 text-xs text-emerald-500">{genMsg}</p>}
        {genErr && <p className="mt-2 text-xs text-red-500">{genErr}</p>}
      </div>

      <ErrorBanner message={error} onRetry={fetchReports} />

      {loading ? (
        <LoadingSpinner label="Loading reports..." />
      ) : reports.length === 0 ? (
        <EmptyState
          title="No reports generated yet"
          description="Select an incident above and generate a PDF investigation report."
        />
      ) : (
        <div className="logsage-card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-xs dark:divide-slate-800">
              <thead className="bg-slate-50 text-slate-500 dark:bg-slate-900/80 dark:text-slate-400">
                <tr>
                  <th className="px-4 py-3 font-semibold">Report</th>
                  <th className="px-4 py-3 font-semibold">Incident</th>
                  <th className="px-4 py-3 font-semibold">Generated At</th>
                  <th className="px-4 py-3 font-semibold text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800/70">
                {reports.map((r) => (
                  <tr key={r.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                    <td className="flex items-center gap-2 px-4 py-2.5 font-medium text-slate-800 dark:text-slate-200">
                      <FileText className="h-4 w-4 shrink-0 text-blue-500" />
                      <span>Report #{r.id}</span>
                    </td>
                    <td className="px-4 py-2.5 text-slate-600 dark:text-slate-300">
                      <span className="font-mono">INC-{r.incident_id}</span>
                      {r.title && <span className="ml-1.5 text-slate-500">— {r.title}</span>}
                    </td>
                    <td className="whitespace-nowrap px-4 py-2.5 text-slate-500 dark:text-slate-400">
                      {r.generated_at ? new Date(r.generated_at).toLocaleString() : '—'}
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => handleDownload(r.incident_id)}
                          disabled={downloading === r.incident_id}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
                        >
                          {downloading === r.incident_id ? (
                            <Loader2 className="h-3 w-3 animate-spin" />
                          ) : (
                            <Download className="h-3 w-3" />
                          )}
                          Download
                        </button>
                        <button
                          type="button"
                          onClick={() => handleRegenerate(r.incident_id)}
                          disabled={regenerating === r.incident_id}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
                        >
                          {regenerating === r.incident_id ? (
                            <Loader2 className="h-3 w-3 animate-spin" />
                          ) : (
                            <RefreshCw className="h-3 w-3" />
                          )}
                          Regenerate
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

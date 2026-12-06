import React, { useCallback, useEffect, useState } from 'react';
import { Activity, Loader2, Zap } from 'lucide-react';
import { anomaliesApi, extractApiError, uploadsApi } from '../services/api';
import AnomalyList from '../components/anomalies/AnomalyList';
import { EmptyState, ErrorBanner, LoadingSpinner } from '../components/common/StateBlocks';

const SEVERITY_OPTIONS = ['ALL', 'CRITICAL', 'HIGH', 'MEDIUM', 'LOW'];
const PAGE_SIZE = 20;

export default function Anomalies() {
  const [anomalies, setAnomalies] = useState([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  // Detection
  const [files, setFiles] = useState([]);
  const [detectFileId, setDetectFileId] = useState('');
  const [detecting, setDetecting] = useState(false);
  const [detectMsg, setDetectMsg] = useState('');
  const [detectErr, setDetectErr] = useState('');

  // Filters
  const [filterFile, setFilterFile] = useState('');
  const [filterSeverity, setFilterSeverity] = useState('ALL');

  useEffect(() => {
    uploadsApi
      .list()
      .then((data) => {
        const list = Array.isArray(data) ? data : data.items || [];
        setFiles(list);
        if (list.length > 0) {
          setDetectFileId((prev) => prev || String(list[0].id));
        }
      })
      .catch(() => {});
  }, []);

  const fetchAnomalies = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const params = { page, page_size: PAGE_SIZE };
      if (filterFile) params.file_id = filterFile;
      if (filterSeverity !== 'ALL') params.severity = filterSeverity;
      const data = await anomaliesApi.list(params);
      setAnomalies(data.items || []);
      setTotal(data.total || 0);
      setTotalPages(data.total_pages || Math.max(Math.ceil((data.total || 0) / PAGE_SIZE), 1));
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }, [page, filterFile, filterSeverity]);

  useEffect(() => {
    fetchAnomalies();
  }, [fetchAnomalies]);

  const handleDetect = async () => {
    if (!detectFileId) {
      setDetectErr('Select a file first.');
      return;
    }
    setDetecting(true);
    setDetectMsg('');
    setDetectErr('');
    try {
      const result = await anomaliesApi.detect(detectFileId);
      const count = result?.anomalies_detected ?? 0;
      const windows = result?.windows_evaluated ?? 0;
      if (result && result.model_available === false) {
        setDetectErr(result.message || 'ML model is not trained yet.');
      } else {
        setDetectMsg(
          result?.message ||
            `Evaluated ${windows} window(s); detected ${count} anomal${count === 1 ? 'y' : 'ies'}.`
        );
      }
      setPage(1);
      fetchAnomalies();
    } catch (err) {
      setDetectErr(extractApiError(err, 'Anomaly detection failed.'));
    } finally {
      setDetecting(false);
    }
  };

  const start = total === 0 ? 0 : (page - 1) * PAGE_SIZE + 1;
  const end = Math.min(page * PAGE_SIZE, total);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900 dark:text-white">Anomaly Detection</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Machine learning-powered anomaly detection using Isolation Forest
        </p>
      </div>

      {/* Detection Controls */}
      <div className="logsage-card p-4">
        <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-white">
          <Zap className="h-4 w-4 text-amber-500" />
          Run Anomaly Detection
        </h2>
        <div className="flex flex-wrap items-end gap-3">
          <div className="min-w-[200px] flex-1">
            <label
              htmlFor="detect-file-select"
              className="mb-1 block text-[11px] font-medium text-slate-500 dark:text-slate-400"
            >
              Select Log File
            </label>
            <select
              id="detect-file-select"
              value={detectFileId}
              onChange={(e) => setDetectFileId(e.target.value)}
              className="logsage-input py-1.5 text-xs"
            >
              <option value="">— Select a file —</option>
              {files.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.original_filename}
                </option>
              ))}
            </select>
          </div>
          <button
            type="button"
            onClick={handleDetect}
            disabled={detecting || !detectFileId}
            className="inline-flex items-center gap-1.5 rounded-lg bg-gradient-to-r from-blue-600 to-violet-600 px-4 py-[7px] text-xs font-semibold text-white hover:opacity-95 disabled:opacity-60"
          >
            {detecting ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Activity className="h-3.5 w-3.5" />}
            {detecting ? 'Detecting...' : 'Run Detection'}
          </button>
        </div>
        {detectMsg && <p className="mt-3 text-xs text-emerald-500">{detectMsg}</p>}
        {detectErr && <p className="mt-3 text-xs text-red-500">{detectErr}</p>}
      </div>

      {/* Filter Bar */}
      <div className="flex flex-wrap items-end gap-3">
        <div className="min-w-[140px]">
          <label
            htmlFor="anomaly-file-filter"
            className="mb-1 block text-[11px] font-medium text-slate-500 dark:text-slate-400"
          >
            File
          </label>
          <select
            id="anomaly-file-filter"
            value={filterFile}
            onChange={(e) => {
              setFilterFile(e.target.value);
              setPage(1);
            }}
            className="logsage-input py-1.5 text-xs"
          >
            <option value="">All Files</option>
            {files.map((f) => (
              <option key={f.id} value={f.id}>
                {f.original_filename}
              </option>
            ))}
          </select>
        </div>
        <div className="min-w-[120px]">
          <label
            htmlFor="anomaly-severity-filter"
            className="mb-1 block text-[11px] font-medium text-slate-500 dark:text-slate-400"
          >
            Severity
          </label>
          <select
            id="anomaly-severity-filter"
            value={filterSeverity}
            onChange={(e) => {
              setFilterSeverity(e.target.value);
              setPage(1);
            }}
            className="logsage-input py-1.5 text-xs"
          >
            {SEVERITY_OPTIONS.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </div>
      </div>

      <ErrorBanner message={error} onRetry={fetchAnomalies} />

      {loading ? (
        <LoadingSpinner label="Loading anomalies..." />
      ) : anomalies.length === 0 ? (
        <EmptyState
          title="No anomalies detected yet"
          description="Upload a log file and run anomaly detection to identify unusual system behavior."
        />
      ) : (
        <>
          <div className="text-xs text-slate-500 dark:text-slate-400">
            Showing {start}–{end} of {total} anomalies
          </div>

          <AnomalyList anomalies={anomalies} />

          {/* Pagination */}
          <div className="flex items-center justify-between">
            <button
              type="button"
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              disabled={page <= 1}
              className="rounded-lg border border-slate-300 px-3.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-40 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              Previous
            </button>
            <span className="text-xs text-slate-500 dark:text-slate-400">
              Page {page} of {totalPages}
            </span>
            <button
              type="button"
              onClick={() => setPage((p) => p + 1)}
              disabled={page >= totalPages || end >= total}
              className="rounded-lg border border-slate-300 px-3.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-40 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              Next
            </button>
          </div>
        </>
      )}
    </div>
  );
}

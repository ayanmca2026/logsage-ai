import React, { useCallback, useEffect, useState } from 'react';
import { Filter, ScrollText, Search, X } from 'lucide-react';
import { extractApiError, logsApi, uploadsApi } from '../services/api';
import LogTable from '../components/logs/LogTable';
import SeverityBadge from '../components/common/SeverityBadge';
import { EmptyState, ErrorBanner, LoadingSpinner } from '../components/common/StateBlocks';

const SEVERITY_OPTIONS = ['ALL', 'CRITICAL', 'ERROR', 'WARNING', 'INFO', 'DEBUG', 'UNKNOWN'];
const PAGE_SIZE = 50;

export default function Logs() {
  const [logs, setLogs] = useState([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [selectedLog, setSelectedLog] = useState(null);

  // Filters
  const [files, setFiles] = useState([]);
  const [fileId, setFileId] = useState('');
  const [severity, setSeverity] = useState('ALL');
  const [search, setSearch] = useState('');
  const [appliedFilters, setAppliedFilters] = useState({ fileId: '', severity: 'ALL', search: '' });

  useEffect(() => {
    uploadsApi
      .list()
      .then((data) => setFiles(Array.isArray(data) ? data : data.items || []))
      .catch(() => {});
  }, []);

  const fetchLogs = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const params = { page, page_size: PAGE_SIZE };
      if (appliedFilters.fileId) params.file_id = appliedFilters.fileId;
      if (appliedFilters.severity !== 'ALL') params.severity = appliedFilters.severity;
      if (appliedFilters.search) params.search = appliedFilters.search;
      const data = await logsApi.list(params);
      setLogs(data.items || []);
      setTotal(data.total || 0);
      setTotalPages(data.total_pages || Math.max(Math.ceil((data.total || 0) / PAGE_SIZE), 1));
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }, [page, appliedFilters]);

  useEffect(() => {
    fetchLogs();
  }, [fetchLogs]);

  const applyFilters = () => {
    setPage(1);
    setSelectedLog(null);
    setAppliedFilters({ fileId, severity, search });
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter') applyFilters();
  };

  const start = total === 0 ? 0 : (page - 1) * PAGE_SIZE + 1;
  const end = Math.min(page * PAGE_SIZE, total);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900 dark:text-white">Log Explorer</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Browse, search and filter parsed log entries
        </p>
      </div>

      {/* Filter Bar */}
      <div className="logsage-card flex flex-wrap items-end gap-3 p-4">
        <div className="min-w-[140px]">
          <label
            htmlFor="log-file-filter"
            className="mb-1 block text-[11px] font-medium text-slate-500 dark:text-slate-400"
          >
            File
          </label>
          <select
            id="log-file-filter"
            value={fileId}
            onChange={(e) => setFileId(e.target.value)}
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
            htmlFor="log-severity-filter"
            className="mb-1 block text-[11px] font-medium text-slate-500 dark:text-slate-400"
          >
            Severity
          </label>
          <select
            id="log-severity-filter"
            value={severity}
            onChange={(e) => setSeverity(e.target.value)}
            className="logsage-input py-1.5 text-xs"
          >
            {SEVERITY_OPTIONS.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </div>

        <div className="min-w-[200px] flex-1">
          <label
            htmlFor="log-search-input"
            className="mb-1 block text-[11px] font-medium text-slate-500 dark:text-slate-400"
          >
            Search
          </label>
          <div className="relative">
            <Search className="absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
            <input
              id="log-search-input"
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyDown={handleKeyDown}
              className="logsage-input py-1.5 pl-9 text-xs"
              placeholder="Search log messages, sources, or error codes..."
            />
          </div>
        </div>

        <button
          type="button"
          onClick={applyFilters}
          className="inline-flex items-center gap-1.5 rounded-lg bg-gradient-to-r from-blue-600 to-violet-600 px-4 py-[7px] text-xs font-semibold text-white hover:opacity-95"
        >
          <Filter className="h-3.5 w-3.5" />
          Apply
        </button>
      </div>

      <ErrorBanner message={error} onRetry={fetchLogs} />

      {loading ? (
        <LoadingSpinner label="Loading log entries..." />
      ) : logs.length === 0 ? (
        <EmptyState
          title="No log entries found"
          description="Adjust your filters or upload a log file first."
        />
      ) : (
        <>
          <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
            <span>
              Showing {start}–{end} of {total.toLocaleString()} entries
            </span>
            <span className="flex items-center gap-1">
              <ScrollText className="h-3.5 w-3.5" /> Page {page} of {totalPages}
            </span>
          </div>

          <LogTable
            logs={logs}
            selectedLogId={selectedLog?.id}
            onSelectLog={(entry) => setSelectedLog(entry)}
          />

          {selectedLog && (
            <div className="logsage-card p-4 text-xs">
              <div className="mb-2 flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="font-mono font-semibold">Log #{selectedLog.id}</span>
                  <SeverityBadge severity={selectedLog.severity} />
                  <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] dark:bg-slate-800">
                    {selectedLog.classification_method}
                  </span>
                </div>
                <button
                  type="button"
                  onClick={() => setSelectedLog(null)}
                  aria-label="Close log details"
                  className="rounded p-1 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
              <div className="grid grid-cols-1 gap-2 text-slate-600 dark:text-slate-300 md:grid-cols-3">
                <div>
                  <span className="font-semibold">File ID:</span> #{selectedLog.log_file_id} (Line{' '}
                  {selectedLog.line_number})
                </div>
                <div>
                  <span className="font-semibold">Source / Component:</span>{' '}
                  {selectedLog.source || 'application'} / {selectedLog.component || '—'}
                </div>
                <div>
                  <span className="font-semibold">Error Code:</span> {selectedLog.error_code || '—'}
                </div>
              </div>
              {selectedLog.normalized_template && (
                <div className="mt-2">
                  <span className="font-semibold text-slate-500 dark:text-slate-400">
                    Drain3 Template ({selectedLog.template_hash}):
                  </span>
                  <p className="mt-1 rounded bg-slate-50 p-2 font-mono text-[11px] dark:bg-slate-900">
                    {selectedLog.normalized_template}
                  </p>
                </div>
              )}
              <div className="mt-2">
                <span className="font-semibold text-slate-500 dark:text-slate-400">Full Message:</span>
                <p className="mt-1 rounded bg-slate-50 p-2 font-mono text-[11px] dark:bg-slate-900">
                  {selectedLog.message}
                </p>
              </div>
            </div>
          )}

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

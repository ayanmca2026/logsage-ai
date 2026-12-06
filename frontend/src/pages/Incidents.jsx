import React, { useCallback, useEffect, useState } from 'react';
import { ChevronLeft, ChevronRight, ShieldAlert } from 'lucide-react';
import { extractApiError, incidentsApi, reportsApi } from '../services/api';
import SeverityBadge from '../components/common/SeverityBadge';
import StatusBadge from '../components/common/StatusBadge';
import IncidentDetailPanel from '../components/incidents/IncidentDetailPanel';
import { EmptyState, ErrorBanner, LoadingSpinner } from '../components/common/StateBlocks';

const STATUS_OPTIONS = ['ALL', 'OPEN', 'INVESTIGATING', 'RESOLVED', 'CLOSED'];
const SEVERITY_OPTIONS = ['ALL', 'CRITICAL', 'HIGH', 'MEDIUM', 'LOW'];
const PAGE_SIZE = 20;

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

export default function Incidents() {
  const [incidents, setIncidents] = useState([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  // Filters
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [severityFilter, setSeverityFilter] = useState('ALL');

  // Selected incident detail
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);

  // Actions
  const [updatingStatus, setUpdatingStatus] = useState(false);
  const [explaining, setExplaining] = useState(false);
  const [downloadingPdf, setDownloadingPdf] = useState(false);

  const fetchList = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const params = { page, page_size: PAGE_SIZE };
      if (statusFilter !== 'ALL') params.status = statusFilter;
      if (severityFilter !== 'ALL') params.severity = severityFilter;
      const data = await incidentsApi.list(params);
      setIncidents(data.items || []);
      setTotal(data.total || 0);
      setTotalPages(data.total_pages || Math.max(Math.ceil((data.total || 0) / PAGE_SIZE), 1));
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }, [page, statusFilter, severityFilter]);

  useEffect(() => {
    fetchList();
  }, [fetchList]);

  const fetchDetail = useCallback(async (id) => {
    setDetailLoading(true);
    try {
      const data = await incidentsApi.get(id);
      setDetail(data);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load incident detail.'));
    } finally {
      setDetailLoading(false);
    }
  }, []);

  useEffect(() => {
    if (selectedId) fetchDetail(selectedId);
    else setDetail(null);
  }, [selectedId, fetchDetail]);

  const handleStatusChange = async (id, newStatus) => {
    setUpdatingStatus(true);
    try {
      await incidentsApi.update(id, { status: newStatus });
      await fetchDetail(id);
      fetchList();
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setUpdatingStatus(false);
    }
  };

  const handleExplain = async (id) => {
    setExplaining(true);
    try {
      await incidentsApi.explain(id);
      await fetchDetail(id);
    } catch (err) {
      setError(extractApiError(err, 'Explanation generation failed.'));
    } finally {
      setExplaining(false);
    }
  };

  const handleDownloadPdf = async (id) => {
    setDownloadingPdf(true);
    try {
      const blob = await reportsApi.downloadBlob(id);
      triggerDownload(blob, `logsage_incident_${id}_report.pdf`);
    } catch (err) {
      setError(extractApiError(err, 'PDF download failed.'));
    } finally {
      setDownloadingPdf(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900 dark:text-white">Incidents</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          AI-generated incident reports with RAG-powered explanations
        </p>
      </div>

      <ErrorBanner
        message={error}
        onRetry={() => {
          setError('');
          fetchList();
        }}
      />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left Panel — List */}
        <div className="lg:col-span-5 xl:col-span-4">
          <div className="mb-4 flex flex-wrap gap-2">
            <select
              aria-label="Filter incidents by status"
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value);
                setPage(1);
              }}
              className="logsage-input w-auto py-1.5 text-xs"
            >
              {STATUS_OPTIONS.map((s) => (
                <option key={s} value={s}>
                  {s === 'ALL' ? 'All Statuses' : s}
                </option>
              ))}
            </select>
            <select
              aria-label="Filter incidents by severity"
              value={severityFilter}
              onChange={(e) => {
                setSeverityFilter(e.target.value);
                setPage(1);
              }}
              className="logsage-input w-auto py-1.5 text-xs"
            >
              {SEVERITY_OPTIONS.map((s) => (
                <option key={s} value={s}>
                  {s === 'ALL' ? 'All Severities' : s}
                </option>
              ))}
            </select>
          </div>

          {loading ? (
            <LoadingSpinner label="Loading incidents..." />
          ) : incidents.length === 0 ? (
            <EmptyState
              title="No incidents found"
              description="Upload logs and run anomaly detection to generate incidents."
            />
          ) : (
            <div className="space-y-2">
              {incidents.map((inc) => (
                <button
                  key={inc.id}
                  type="button"
                  onClick={() => setSelectedId(inc.id)}
                  className={`logsage-card w-full p-3 text-left transition-colors ${
                    selectedId === inc.id
                      ? 'border-blue-500 ring-1 ring-blue-500/30'
                      : 'hover:border-slate-300 dark:hover:border-slate-700'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
                      INC-{inc.id}
                    </span>
                    <div className="flex items-center gap-1.5">
                      <SeverityBadge severity={inc.severity} />
                      <StatusBadge status={inc.status} />
                    </div>
                  </div>
                  <h3 className="mt-1.5 truncate text-sm font-semibold text-slate-900 dark:text-slate-100">
                    {inc.title}
                  </h3>
                  <div className="mt-1 flex items-center gap-3 text-[11px] text-slate-500 dark:text-slate-400">
                    <span>{inc.occurrence_count} occurrence(s)</span>
                    <span>{new Date(inc.first_occurrence).toLocaleDateString()}</span>
                  </div>
                </button>
              ))}

              {/* Pagination */}
              <div className="flex items-center justify-between pt-2">
                <button
                  type="button"
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  disabled={page <= 1}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-medium disabled:opacity-40 dark:border-slate-700"
                >
                  <ChevronLeft className="h-3 w-3" /> Prev
                </button>
                <span className="text-[11px] text-slate-500">
                  {page} / {totalPages} ({total})
                </span>
                <button
                  type="button"
                  onClick={() => setPage((p) => p + 1)}
                  disabled={page >= totalPages}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-medium disabled:opacity-40 dark:border-slate-700"
                >
                  Next <ChevronRight className="h-3 w-3" />
                </button>
              </div>
            </div>
          )}
        </div>

        {/* Right Panel — Detail */}
        <div className="lg:col-span-7 xl:col-span-8">
          {!selectedId ? (
            <div className="logsage-card flex flex-col items-center justify-center px-6 py-16 text-center">
              <div className="mb-3 rounded-full bg-slate-100 p-3 dark:bg-slate-800">
                <ShieldAlert className="h-6 w-6 text-slate-400" />
              </div>
              <h3 className="text-sm font-semibold text-slate-700 dark:text-slate-200">
                Select an incident
              </h3>
              <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                Choose an incident from the list to view its full details and AI explanation.
              </p>
            </div>
          ) : detailLoading ? (
            <LoadingSpinner label="Loading incident detail..." />
          ) : detail ? (
            <IncidentDetailPanel
              incident={detail}
              onStatusChange={handleStatusChange}
              onExplain={handleExplain}
              onDownloadPdf={handleDownloadPdf}
              updatingStatus={updatingStatus}
              explaining={explaining}
              downloadingPdf={downloadingPdf}
            />
          ) : null}
        </div>
      </div>
    </div>
  );
}

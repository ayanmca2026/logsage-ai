import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  Cpu,
  FileText,
  ScrollText,
  ShieldAlert,
} from 'lucide-react';
import { analyticsApi, extractApiError, incidentsApi, uploadsApi } from '../services/api';
import MetricCard from '../components/dashboard/MetricCard';
import AnalyticsCharts from '../components/dashboard/AnalyticsCharts';
import SeverityBadge from '../components/common/SeverityBadge';
import StatusBadge from '../components/common/StatusBadge';
import { EmptyState, ErrorBanner, LoadingSpinner } from '../components/common/StateBlocks';

function formatBytes(bytes) {
  if (!bytes || bytes === 0) return '0 B';
  const k = 1024;
  const sizes = ['B', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return `${parseFloat((bytes / Math.pow(k, i)).toFixed(1))} ${sizes[i]}`;
}

export default function Dashboard() {
  const [overview, setOverview] = useState(null);
  const [trendsData, setTrendsData] = useState(null);
  const [severityData, setSeverityData] = useState(null);
  const [recentIncidents, setRecentIncidents] = useState([]);
  const [recentUploads, setRecentUploads] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const fetchAll = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [ov, tr, sv, incRes, upRes] = await Promise.all([
        analyticsApi.overview(),
        analyticsApi.trends(),
        analyticsApi.severity(),
        incidentsApi.list({ page: 1, page_size: 5 }),
        uploadsApi.list(),
      ]);
      setOverview(ov);
      setTrendsData(tr);
      setSeverityData(sv);
      setRecentIncidents(incRes?.items || []);
      setRecentUploads((upRes?.items || []).slice(0, 5));
    } catch (err) {
      setError(extractApiError(err, 'Failed to load dashboard data.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchAll();
  }, [fetchAll]);

  if (loading) return <LoadingSpinner label="Loading dashboard..." />;

  const totalFiles = overview?.total_uploaded_files ?? 0;
  const totalLogs = overview?.total_processed_logs ?? 0;
  const totalAnomalies = overview?.total_detected_anomalies ?? 0;
  const openIncidents = overview?.total_open_incidents ?? 0;
  const investigatingIncidents = overview?.total_investigating_incidents ?? 0;
  const activeIncidents = openIncidents + investigatingIncidents;
  const closedIncidents =
    (overview?.total_resolved_incidents ?? 0) + (overview?.total_closed_incidents ?? 0);
  const errorLogs = overview?.total_error_logs ?? 0;
  const criticalLogs = overview?.total_critical_logs ?? 0;
  const highSeverityLogs = errorLogs + criticalLogs;
  const errorRate = totalLogs > 0 ? ((highSeverityLogs / totalLogs) * 100).toFixed(1) : '0.0';
  const mlReady = Boolean(overview?.ml_model_ready);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white">Dashboard</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Real-time overview of your log analysis pipeline
          </p>
        </div>
        <Link
          to="/upload"
          className="inline-flex items-center gap-2 rounded-lg bg-gradient-to-r from-blue-600 to-violet-600 px-3.5 py-2 text-xs font-semibold text-white hover:opacity-95"
        >
          Upload Log File
        </Link>
      </div>

      <ErrorBanner message={error} onRetry={fetchAll} />

      {totalLogs === 0 && !error ? (
        <EmptyState
          title="No logs analyzed yet"
          description="Upload your first log file to start analyzing application behavior with ML-powered anomaly detection."
          action={
            <Link
              to="/upload"
              className="inline-flex items-center gap-2 rounded-lg bg-gradient-to-r from-blue-600 to-violet-600 px-4 py-2 text-sm font-semibold text-white hover:opacity-95"
            >
              Upload Logs
            </Link>
          }
        />
      ) : (
        <>
          <div className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-6">
            <MetricCard
              title="Log Files"
              value={totalFiles}
              subtitle="Uploaded & parsed"
              icon={FileText}
              accent="blue"
            />
            <MetricCard
              title="Processed Logs"
              value={totalLogs.toLocaleString()}
              subtitle={`${overview?.total_warning_logs ?? 0} warnings`}
              icon={ScrollText}
              accent="sky"
            />
            <MetricCard
              title="Anomalies"
              value={totalAnomalies}
              subtitle="Isolation Forest flags"
              icon={Activity}
              accent="violet"
            />
            <MetricCard
              title="Active Incidents"
              value={activeIncidents}
              subtitle={`${closedIncidents} resolved/closed`}
              icon={ShieldAlert}
              accent="red"
            />
            <MetricCard
              title="Errors & Critical"
              value={highSeverityLogs.toLocaleString()}
              subtitle={`${errorRate}% of total logs`}
              icon={AlertTriangle}
              accent="amber"
            />
            <MetricCard
              title="ML Engine"
              value={mlReady ? 'Ready' : 'Not Trained'}
              subtitle={mlReady ? 'IsolationForest active' : 'Run ml/scripts/train.py'}
              icon={Cpu}
              accent={mlReady ? 'emerald' : 'rose'}
            />
          </div>

          <AnalyticsCharts trendsData={trendsData} severityData={severityData} />

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            {/* Recent Incidents */}
            <div className="logsage-card p-4">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                  Recent Incidents
                </h2>
                <Link to="/incidents" className="text-xs font-medium text-blue-500 hover:underline">
                  View all
                </Link>
              </div>
              {recentIncidents.length === 0 ? (
                <p className="py-4 text-xs text-slate-500 dark:text-slate-400">
                  No incidents generated yet.
                </p>
              ) : (
                <div className="space-y-2">
                  {recentIncidents.map((inc) => (
                    <div
                      key={inc.id}
                      className="flex items-center justify-between gap-3 rounded-lg border border-slate-200 p-2.5 text-xs dark:border-slate-800"
                    >
                      <div className="min-w-0 flex-1">
                        <p className="truncate font-semibold text-slate-800 dark:text-slate-100">
                          INC-{inc.id}: {inc.title}
                        </p>
                        <p className="mt-0.5 text-[11px] text-slate-500 dark:text-slate-400">
                          {inc.occurrence_count} occurrence(s) ·{' '}
                          {new Date(inc.last_occurrence).toLocaleString()}
                        </p>
                      </div>
                      <div className="flex shrink-0 items-center gap-1.5">
                        <SeverityBadge severity={inc.severity} />
                        <StatusBadge status={inc.status} />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Recent Uploads */}
            <div className="logsage-card p-4">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                  Recent Uploads
                </h2>
                <Link to="/upload" className="text-xs font-medium text-blue-500 hover:underline">
                  Manage files
                </Link>
              </div>
              {recentUploads.length === 0 ? (
                <p className="py-4 text-xs text-slate-500 dark:text-slate-400">
                  No log files uploaded yet.
                </p>
              ) : (
                <div className="space-y-2">
                  {recentUploads.map((f) => (
                    <div
                      key={f.id}
                      className="flex items-center justify-between gap-3 rounded-lg border border-slate-200 p-2.5 text-xs dark:border-slate-800"
                    >
                      <div className="min-w-0 flex-1">
                        <p className="truncate font-semibold text-slate-800 dark:text-slate-100">
                          {f.original_filename}
                        </p>
                        <p className="mt-0.5 text-[11px] text-slate-500 dark:text-slate-400">
                          {f.parsed_count} parsed · {formatBytes(f.file_size_bytes)} ·{' '}
                          {new Date(f.created_at).toLocaleString()}
                        </p>
                      </div>
                      <span className="shrink-0 rounded-full bg-emerald-500/15 px-2 py-0.5 text-[11px] font-medium text-emerald-500">
                        {f.status}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}

import React from 'react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

const PIE_COLORS = ['#ef4444', '#f97316', '#f59e0b', '#38bdf8', '#8b5cf6', '#64748b'];

function ChartCard({ title, subtitle, children }) {
  return (
    <div className="logsage-card p-4">
      <div className="mb-3">
        <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">{title}</h3>
        {subtitle && <p className="text-xs text-slate-500 dark:text-slate-400">{subtitle}</p>}
      </div>
      <div className="h-60 w-full">{children}</div>
    </div>
  );
}

export default function AnalyticsCharts({ trendsData, severityData }) {
  const trends = trendsData?.trends || [];
  const patterns = (trendsData?.common_error_patterns || []).map((p) => ({
    name: p.normalized_template.slice(0, 26) + (p.normalized_template.length > 26 ? '…' : ''),
    count: p.occurrence_count,
  }));
  const logSeverity = (severityData?.log_severity_distribution || []).filter((d) => d.count > 0);
  const incSeverity = severityData?.incident_severity_distribution || [];

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
      {/* 1. Logs over time */}
      <ChartCard title="Logs Over Time" subtitle="Total processed events per time bucket">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={trends}>
            <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
            <XAxis dataKey="bucket" tick={{ fontSize: 10 }} stroke="#94a3b8" />
            <YAxis tick={{ fontSize: 10 }} stroke="#94a3b8" />
            <Tooltip />
            <Area type="monotone" dataKey="total_logs" stroke="#3b82f6" fill="#3b82f6" fillOpacity={0.2} />
          </AreaChart>
        </ResponsiveContainer>
      </ChartCard>

      {/* 2. Errors over time */}
      <ChartCard title="Errors & Warnings Over Time" subtitle="CRITICAL, ERROR, and WARNING trends">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={trends}>
            <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
            <XAxis dataKey="bucket" tick={{ fontSize: 10 }} stroke="#94a3b8" />
            <YAxis tick={{ fontSize: 10 }} stroke="#94a3b8" />
            <Tooltip />
            <Legend />
            <Line type="monotone" dataKey="critical_logs" name="Critical" stroke="#f43f5e" strokeWidth={2} />
            <Line type="monotone" dataKey="error_logs" name="Error" stroke="#ef4444" strokeWidth={2} />
            <Line type="monotone" dataKey="warning_logs" name="Warning" stroke="#f59e0b" strokeWidth={2} />
          </LineChart>
        </ResponsiveContainer>
      </ChartCard>

      {/* 3. Severity distribution */}
      <ChartCard title="Log Severity Distribution" subtitle="Breakdown across classified levels">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={logSeverity.length ? logSeverity : [{ severity: 'NONE', count: 1 }]}
              dataKey="count"
              nameKey="severity"
              cx="50%"
              cy="50%"
              innerRadius={48}
              outerRadius={80}
              paddingAngle={2}
            >
              {(logSeverity.length ? logSeverity : [{ severity: 'NONE', count: 1 }]).map((_, idx) => (
                <Cell key={idx} fill={logSeverity.length ? PIE_COLORS[idx % PIE_COLORS.length] : '#334155'} />
              ))}
            </Pie>
            <Tooltip />
            <Legend />
          </PieChart>
        </ResponsiveContainer>
      </ChartCard>

      {/* 4. Anomaly detection trends */}
      <ChartCard title="Anomaly Detection Trends" subtitle="Isolation Forest flagged windows over time">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={trends}>
            <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
            <XAxis dataKey="bucket" tick={{ fontSize: 10 }} stroke="#94a3b8" />
            <YAxis tick={{ fontSize: 10 }} stroke="#94a3b8" allowDecimals={false} />
            <Tooltip />
            <Bar dataKey="anomalies" name="Anomalies" fill="#8b5cf6" radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </ChartCard>

      {/* 5. Most common error patterns */}
      <ChartCard title="Most Common Error Patterns" subtitle="Top Drain3-normalized recurring templates">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={patterns} layout="vertical" margin={{ left: 10, right: 16 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
            <XAxis type="number" tick={{ fontSize: 10 }} stroke="#94a3b8" allowDecimals={false} />
            <YAxis type="category" dataKey="name" width={140} tick={{ fontSize: 10 }} stroke="#94a3b8" />
            <Tooltip />
            <Bar dataKey="count" name="Occurrences" fill="#3b82f6" radius={[0, 4, 4, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </ChartCard>

      {/* 6. Incident severity distribution */}
      <ChartCard title="Incident Severity Distribution" subtitle="Incidents grouped by severity level">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={incSeverity}>
            <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
            <XAxis dataKey="severity" tick={{ fontSize: 11 }} stroke="#94a3b8" />
            <YAxis tick={{ fontSize: 10 }} stroke="#94a3b8" allowDecimals={false} />
            <Tooltip />
            <Bar dataKey="count" name="Incidents" fill="#ec4899" radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </ChartCard>
    </div>
  );
}

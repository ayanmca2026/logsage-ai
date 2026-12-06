import React from 'react';
import { Link, Navigate, Route, Routes } from 'react-router-dom';
import { AlertTriangle } from 'lucide-react';
import Layout from './components/common/Layout';
import ProtectedRoute from './components/common/ProtectedRoute';
import Anomalies from './pages/Anomalies';
import Dashboard from './pages/Dashboard';
import Incidents from './pages/Incidents';
import Login from './pages/Login';
import Logs from './pages/Logs';
import Register from './pages/Register';
import Reports from './pages/Reports';
import UploadLogs from './pages/UploadLogs';

function NotFoundPage() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-slate-50 px-4 text-center dark:bg-[#070b14]">
      <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-blue-600 to-violet-600 text-white shadow-lg">
        <AlertTriangle className="h-7 w-7" />
      </div>
      <h1 className="text-3xl font-bold text-slate-900 dark:text-white">404</h1>
      <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
        The requested LogSage AI page could not be found.
      </p>
      <Link
        to="/dashboard"
        className="mt-5 rounded-lg bg-gradient-to-r from-blue-600 to-violet-600 px-4 py-2 text-xs font-semibold text-white hover:opacity-95"
      >
        Back to Dashboard
      </Link>
    </div>
  );
}

export default function App() {
  return (
    <Routes>
      {/* Public routes */}
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />

      {/* Protected application shell */}
      <Route element={<ProtectedRoute />}>
        <Route element={<Layout />}>
          <Route path="/" element={<Navigate to="/dashboard" replace />} />
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/upload" element={<UploadLogs />} />
          <Route path="/logs" element={<Logs />} />
          <Route path="/anomalies" element={<Anomalies />} />
          <Route path="/incidents" element={<Incidents />} />
          <Route path="/reports" element={<Reports />} />
        </Route>
      </Route>

      {/* Fallback 404 */}
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}

import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  CheckCircle,
  File,
  Loader2,
  Trash2,
  UploadCloud,
  XCircle,
} from 'lucide-react';
import { extractApiError, uploadsApi } from '../services/api';
import { EmptyState, ErrorBanner, LoadingSpinner } from '../components/common/StateBlocks';

function formatBytes(bytes) {
  if (!bytes || bytes === 0) return '0 B';
  const k = 1024;
  const sizes = ['B', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return `${parseFloat((bytes / Math.pow(k, i)).toFixed(1))} ${sizes[i]}`;
}

export default function UploadLogs() {
  const fileInputRef = useRef(null);
  const [files, setFiles] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [uploadResult, setUploadResult] = useState(null);
  const [uploadError, setUploadError] = useState('');
  const [dragOver, setDragOver] = useState(false);
  const [deleting, setDeleting] = useState(null);

  const ALLOWED = ['.txt', '.log', '.csv', '.json'];
  const MAX_SIZE = 25 * 1024 * 1024; // 25 MB default backend limit

  const fetchFiles = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const data = await uploadsApi.list();
      setFiles(Array.isArray(data) ? data : data.items || []);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchFiles();
  }, [fetchFiles]);

  const validateFile = (file) => {
    const ext = file.name.includes('.') ? '.' + file.name.split('.').pop().toLowerCase() : '';
    if (!ALLOWED.includes(ext)) {
      return `Unsupported file type '${ext || 'none'}'. Allowed: ${ALLOWED.join(', ')}`;
    }
    if (file.size === 0) return 'Uploaded file is empty.';
    if (file.size > MAX_SIZE) {
      return `File too large (${formatBytes(file.size)}). Maximum allowed size is 25 MB.`;
    }
    return null;
  };

  const handleUpload = async (file) => {
    const valErr = validateFile(file);
    if (valErr) {
      setUploadError(valErr);
      setUploadResult(null);
      return;
    }

    setUploadError('');
    setUploadResult(null);
    setUploading(true);
    setProgress(0);

    try {
      const result = await uploadsApi.upload(file, (e) => {
        if (e.total) setProgress(Math.round((e.loaded / e.total) * 100));
      });
      setUploadResult(result);
      fetchFiles();
    } catch (err) {
      setUploadError(extractApiError(err, 'Upload failed.'));
    } finally {
      setUploading(false);
    }
  };

  const onDrop = (e) => {
    e.preventDefault();
    setDragOver(false);
    const file = e.dataTransfer.files?.[0];
    if (file) handleUpload(file);
  };

  const onFileSelect = (e) => {
    const file = e.target.files?.[0];
    if (file) handleUpload(file);
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const handleDelete = async (fileId) => {
    if (!window.confirm('Are you sure you want to delete this file and all its parsed data?')) return;
    setDeleting(fileId);
    try {
      await uploadsApi.remove(fileId);
      fetchFiles();
    } catch (err) {
      setError(extractApiError(err, 'Delete failed.'));
    } finally {
      setDeleting(null);
    }
  };

  const uploadedFile = uploadResult?.file;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900 dark:text-white">Upload Logs</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Upload application log files for parsing, classification, anomaly detection, and incident grouping
        </p>
      </div>

      {/* Drop Zone */}
      <div
        role="button"
        tabIndex={0}
        aria-label="Log file upload dropzone"
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={onDrop}
        onClick={() => !uploading && fileInputRef.current?.click()}
        onKeyDown={(e) => {
          if ((e.key === 'Enter' || e.key === ' ') && !uploading) {
            e.preventDefault();
            fileInputRef.current?.click();
          }
        }}
        className={`logsage-card flex cursor-pointer flex-col items-center justify-center gap-3 border-2 border-dashed p-10 transition-colors ${
          dragOver
            ? 'border-blue-500 bg-blue-500/5'
            : 'border-slate-300 hover:border-blue-400 dark:border-slate-700 dark:hover:border-blue-500'
        }`}
      >
        <input
          ref={fileInputRef}
          type="file"
          data-testid="log-file-input"
          accept=".txt,.log,.csv,.json"
          onChange={onFileSelect}
          className="hidden"
        />
        <div className="rounded-xl bg-blue-500/10 p-3 text-blue-500">
          <UploadCloud className="h-8 w-8" />
        </div>
        <div className="text-center">
          <p className="text-sm font-semibold text-slate-700 dark:text-slate-200">
            {uploading ? 'Uploading and analyzing...' : 'Drag & drop your log files here or click to browse'}
          </p>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            Supports .txt, .log, .csv, .json — Max 25 MB
          </p>
        </div>

        {uploading && (
          <div className="mt-2 w-full max-w-xs">
            <div className="h-2 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-700">
              <div
                className="h-full rounded-full bg-gradient-to-r from-blue-600 to-violet-600 transition-all duration-300"
                style={{ width: `${progress}%` }}
              />
            </div>
            <p className="mt-1 text-center text-xs text-slate-500">{progress}%</p>
          </div>
        )}
      </div>

      {/* Upload Result */}
      {uploadResult && (
        <div className="flex items-start gap-2 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 text-xs text-emerald-600 dark:text-emerald-300">
          <CheckCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <div>
            <p>
              <strong>{uploadedFile?.original_filename || 'File'}</strong> uploaded ({uploadedFile?.status || 'PROCESSED'}).
            </p>
            <p className="mt-0.5">
              {uploadResult.message ||
                `Parsed ${uploadedFile?.parsed_count ?? 0} entries, skipped ${uploadedFile?.skipped_count ?? 0}, parse errors ${uploadedFile?.error_count ?? 0}.`}
            </p>
          </div>
        </div>
      )}
      {uploadError && (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-3 text-xs text-red-500"
        >
          <XCircle className="h-4 w-4 shrink-0" />
          <span>{uploadError}</span>
        </div>
      )}

      {/* File History */}
      <div>
        <h2 className="mb-3 text-sm font-semibold text-slate-900 dark:text-white">Upload History</h2>
        <ErrorBanner message={error} onRetry={fetchFiles} />

        {loading ? (
          <LoadingSpinner label="Loading files..." />
        ) : files.length === 0 ? (
          <EmptyState title="No files uploaded" description="Upload a log file above to begin analysis." />
        ) : (
          <div className="logsage-card overflow-hidden">
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-left text-xs dark:divide-slate-800">
                <thead className="bg-slate-50 text-slate-500 dark:bg-slate-900/80 dark:text-slate-400">
                  <tr>
                    <th className="px-4 py-3 font-semibold">Filename</th>
                    <th className="px-4 py-3 font-semibold">Format</th>
                    <th className="px-4 py-3 font-semibold">Size</th>
                    <th className="px-4 py-3 font-semibold">Parsed / Errors</th>
                    <th className="px-4 py-3 font-semibold">Status</th>
                    <th className="px-4 py-3 font-semibold">Uploaded</th>
                    <th className="px-4 py-3 font-semibold text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800/70">
                  {files.map((f) => (
                    <tr key={f.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                      <td className="flex items-center gap-2 px-4 py-2.5 font-medium text-slate-800 dark:text-slate-200">
                        <File className="h-4 w-4 shrink-0 text-blue-500" />
                        <span>{f.original_filename}</span>
                      </td>
                      <td className="whitespace-nowrap px-4 py-2.5 font-mono uppercase text-slate-500 dark:text-slate-400">
                        {f.file_format}
                      </td>
                      <td className="whitespace-nowrap px-4 py-2.5 text-slate-600 dark:text-slate-300">
                        {formatBytes(f.file_size_bytes)}
                      </td>
                      <td className="whitespace-nowrap px-4 py-2.5 font-mono text-slate-600 dark:text-slate-300">
                        {f.parsed_count ?? 0} / {f.total_lines ?? 0}
                        {(f.skipped_count > 0 || f.error_count > 0) && (
                          <span className="ml-1.5 text-amber-500">
                            ({f.skipped_count ?? 0} skipped, {f.error_count ?? 0} err)
                          </span>
                        )}
                      </td>
                      <td className="whitespace-nowrap px-4 py-2.5">
                        <span
                          className={`inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-medium ${
                            f.status === 'PROCESSED'
                              ? 'bg-emerald-500/15 text-emerald-500'
                              : f.status === 'PROCESSED_WITH_WARNINGS'
                              ? 'bg-amber-500/15 text-amber-500'
                              : 'bg-red-500/15 text-red-500'
                          }`}
                        >
                          {f.status}
                        </span>
                      </td>
                      <td className="whitespace-nowrap px-4 py-2.5 text-slate-500 dark:text-slate-400">
                        {f.created_at ? new Date(f.created_at).toLocaleString() : '—'}
                      </td>
                      <td className="px-4 py-2.5 text-right">
                        <button
                          type="button"
                          onClick={() => handleDelete(f.id)}
                          disabled={deleting === f.id}
                          className="rounded-lg p-1.5 text-red-500 hover:bg-red-500/10 disabled:opacity-50"
                          aria-label={`Delete ${f.original_filename}`}
                        >
                          {deleting === f.id ? (
                            <Loader2 className="h-4 w-4 animate-spin" />
                          ) : (
                            <Trash2 className="h-4 w-4" />
                          )}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import Dashboard from '../pages/Dashboard';
import UploadLogs from '../pages/UploadLogs';
import { analyticsApi, incidentsApi, uploadsApi } from '../services/api';

vi.mock('../services/api', async (importOriginal) => {
  const actual = await importOriginal();
  return {
    ...actual,
    analyticsApi: {
      overview: vi.fn(),
      trends: vi.fn(),
      severity: vi.fn(),
    },
    incidentsApi: {
      list: vi.fn(),
    },
    uploadsApi: {
      list: vi.fn(),
      upload: vi.fn(),
      remove: vi.fn(),
    },
  };
});

describe('Dashboard and UploadLogs pages', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders Dashboard metrics from real backend contracts', async () => {
    analyticsApi.overview.mockResolvedValue({
      total_uploaded_files: 3,
      total_processed_logs: 120,
      total_warning_logs: 10,
      total_error_logs: 15,
      total_critical_logs: 5,
      total_detected_anomalies: 4,
      total_open_incidents: 2,
      total_investigating_incidents: 1,
      total_resolved_incidents: 3,
      total_closed_incidents: 0,
      ml_model_ready: true,
      ml_model_status: 'Isolation Forest model loaded and ready',
    });
    analyticsApi.trends.mockResolvedValue({ trends: [], common_error_patterns: [] });
    analyticsApi.severity.mockResolvedValue({
      log_severity_distribution: [{ severity: 'ERROR', count: 15 }],
      incident_severity_distribution: [{ severity: 'HIGH', count: 2 }],
    });
    incidentsApi.list.mockResolvedValue({ items: [], total: 0 });
    uploadsApi.list.mockResolvedValue({ items: [], total: 0 });

    render(
      <MemoryRouter>
        <Dashboard />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Processed Logs')).toBeInTheDocument();
    });
    expect(screen.getByText('120')).toBeInTheDocument();
    expect(screen.getByText('Active Incidents')).toBeInTheDocument();
    expect(screen.getByText('Ready')).toBeInTheDocument();
  });

  it('displays Dashboard error banner when API request fails', async () => {
    analyticsApi.overview.mockRejectedValue(new Error('Backend unavailable'));
    analyticsApi.trends.mockRejectedValue(new Error('Backend unavailable'));
    analyticsApi.severity.mockRejectedValue(new Error('Backend unavailable'));
    incidentsApi.list.mockResolvedValue({ items: [] });
    uploadsApi.list.mockResolvedValue({ items: [] });

    render(
      <MemoryRouter>
        <Dashboard />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Backend unavailable');
    });
  });

  it('validates invalid extension and handles successful upload response', async () => {
    uploadsApi.list.mockResolvedValue({ items: [], total: 0 });
    uploadsApi.upload.mockResolvedValue({
      file: {
        id: 10,
        original_filename: 'app.log',
        file_format: 'txt',
        file_size_bytes: 2048,
        status: 'PROCESSED',
        parsed_count: 12,
        skipped_count: 0,
        error_count: 0,
        total_lines: 12,
        created_at: '2026-11-26T10:00:00Z',
      },
      anomalies_detected: 1,
      incidents_created_or_updated: 1,
      message: 'Parsed 12 log entries.',
    });

    render(
      <MemoryRouter>
        <UploadLogs />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByTestId('log-file-input')).toBeInTheDocument();
    });

    const input = screen.getByTestId('log-file-input');

    // Invalid extension
    const badFile = new File(['bad'], 'script.exe', { type: 'application/octet-stream' });
    fireEvent.change(input, { target: { files: [badFile] } });
    expect(await screen.findByRole('alert')).toHaveTextContent(/unsupported file type/i);

    // Valid .log file
    const goodFile = new File(['2026-11-26 10:00:00 ERROR db: down'], 'app.log', { type: 'text/plain' });
    fireEvent.change(input, { target: { files: [goodFile] } });

    await waitFor(() => {
      expect(screen.getByText(/parsed 12 log entries/i)).toBeInTheDocument();
    });
  });
});

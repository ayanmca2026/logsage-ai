import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import Anomalies from '../pages/Anomalies';
import Incidents from '../pages/Incidents';
import Logs from '../pages/Logs';
import Reports from '../pages/Reports';
import { anomaliesApi, incidentsApi, logsApi, reportsApi, uploadsApi } from '../services/api';

vi.mock('../services/api', async (importOriginal) => {
  const actual = await importOriginal();
  return {
    ...actual,
    uploadsApi: { list: vi.fn() },
    logsApi: { list: vi.fn() },
    anomaliesApi: { list: vi.fn(), detect: vi.fn() },
    incidentsApi: {
      list: vi.fn(),
      get: vi.fn(),
      update: vi.fn(),
      explain: vi.fn(),
    },
    reportsApi: {
      list: vi.fn(),
      generate: vi.fn(),
      downloadBlob: vi.fn(),
    },
  };
});

describe('Logs, Anomalies, Incidents & Reports workflows', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    uploadsApi.list.mockResolvedValue({
      items: [{ id: 1, original_filename: 'prod.log' }],
      total: 1,
    });
  });

  it('renders Logs table and navigates 1-indexed pagination', async () => {
    logsApi.list
      .mockResolvedValueOnce({
        items: [
          {
            id: 1,
            log_file_id: 1,
            line_number: 1,
            timestamp: '2026-11-26T10:00:00Z',
            severity: 'ERROR',
            classification_method: 'explicit',
            source: 'auth',
            message: 'Invalid token signature',
          },
        ],
        total: 60,
        page: 1,
        page_size: 50,
        total_pages: 2,
      })
      .mockResolvedValueOnce({
        items: [
          {
            id: 51,
            log_file_id: 1,
            line_number: 51,
            timestamp: '2026-11-26T10:05:00Z',
            severity: 'INFO',
            classification_method: 'explicit',
            source: 'auth',
            message: 'Page two log entry',
          },
        ],
        total: 60,
        page: 2,
        page_size: 50,
        total_pages: 2,
      });

    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <Logs />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Invalid token signature')).toBeInTheDocument();
    });
    expect(logsApi.list).toHaveBeenCalledWith({ page: 1, page_size: 50 });

    await user.click(screen.getByRole('button', { name: /next/i }));
    await waitFor(() => {
      expect(screen.getByText('Page two log entry')).toBeInTheDocument();
    });
    expect(logsApi.list).toHaveBeenLastCalledWith({ page: 2, page_size: 50 });
  });

  it('triggers anomaly detection and displays anomalies_detected count', async () => {
    anomaliesApi.list.mockResolvedValue({ items: [], total: 0, page: 1, page_size: 20, total_pages: 1 });
    anomaliesApi.detect.mockResolvedValue({
      log_file_id: 1,
      model_available: true,
      windows_evaluated: 4,
      anomalies_detected: 2,
      message: 'Evaluated 4 window(s); detected 2 anomaly window(s).',
    });

    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <Anomalies />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /run detection/i })).not.toBeDisabled();
    });

    await user.click(screen.getByRole('button', { name: /run detection/i }));
    await waitFor(() => {
      expect(screen.getByText(/detected 2 anomaly window/i)).toBeInTheDocument();
    });
    expect(anomaliesApi.detect).toHaveBeenCalledWith('1');
  });

  it('selects an incident and updates its status', async () => {
    const incSummary = {
      id: 7,
      title: '[CRITICAL] Database down',
      description: 'Pool exhausted',
      severity: 'CRITICAL',
      status: 'OPEN',
      occurrence_count: 5,
      first_occurrence: '2026-11-26T10:00:00Z',
      last_occurrence: '2026-11-26T10:02:00Z',
    };
    incidentsApi.list.mockResolvedValue({
      items: [incSummary],
      total: 1,
      page: 1,
      page_size: 20,
      total_pages: 1,
    });
    incidentsApi.get.mockResolvedValue({
      ...incSummary,
      related_logs: [],
      related_anomalies: [],
      ai_explanation: null,
    });
    incidentsApi.update.mockResolvedValue({ ...incSummary, status: 'RESOLVED' });

    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <Incidents />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('[CRITICAL] Database down')).toBeInTheDocument();
    });

    await user.click(screen.getByText('[CRITICAL] Database down'));
    await waitFor(() => {
      expect(screen.getByLabelText(/incident status/i)).toBeInTheDocument();
    });

    await user.selectOptions(screen.getByLabelText(/incident status/i), 'RESOLVED');
    await waitFor(() => {
      expect(incidentsApi.update).toHaveBeenCalledWith(7, { status: 'RESOLVED' });
    });
  });

  it('downloads PDF report on Reports page', async () => {
    URL.createObjectURL = vi.fn(() => 'blob:mock-url');
    URL.revokeObjectURL = vi.fn();

    incidentsApi.list.mockResolvedValue({ items: [{ id: 7, title: 'DB Outage' }] });
    reportsApi.list.mockResolvedValue({
      items: [
        {
          id: 3,
          incident_id: 7,
          title: 'Incident INC-7: DB Outage',
          generated_at: '2026-11-26T10:15:00Z',
        },
      ],
      total: 1,
    });
    reportsApi.downloadBlob.mockResolvedValue(new Blob(['%PDF-1.4'], { type: 'application/pdf' }));

    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <Reports />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText(/Report #3/i)).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /download/i }));
    await waitFor(() => {
      expect(reportsApi.downloadBlob).toHaveBeenCalledWith(7);
    });
  });
});

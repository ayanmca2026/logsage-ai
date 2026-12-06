import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api/v1';

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem('logsage_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      const currentPath = window.location.pathname;
      localStorage.removeItem('logsage_token');
      localStorage.removeItem('logsage_user');
      if (currentPath !== '/login' && currentPath !== '/register') {
        window.dispatchEvent(new Event('logsage:unauthorized'));
      }
    }
    return Promise.reject(error);
  }
);

export function extractApiError(err, fallback = 'Request failed. Please try again.') {
  const detail = err?.response?.data?.detail;
  if (typeof detail === 'string') return detail;
  if (detail && typeof detail === 'object') {
    if (typeof detail.message === 'string') return detail.message;
  }
  if (Array.isArray(detail) && detail.length > 0) {
    return detail.map((d) => d.msg || String(d)).join('; ');
  }
  return err?.message || fallback;
}

export const authApi = {
  register: (payload) => apiClient.post('/auth/register', payload).then((r) => r.data),
  login: (payload) => apiClient.post('/auth/login', payload).then((r) => r.data),
  me: () => apiClient.get('/auth/me').then((r) => r.data),
};

export const uploadsApi = {
  upload: (file, onUploadProgress) => {
    const formData = new FormData();
    formData.append('file', file);
    return apiClient
      .post('/uploads', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
        onUploadProgress,
      })
      .then((r) => r.data);
  },
  list: () => apiClient.get('/uploads').then((r) => r.data),
  get: (fileId) => apiClient.get(`/uploads/${fileId}`).then((r) => r.data),
  remove: (fileId) => apiClient.delete(`/uploads/${fileId}`),
};

export const logsApi = {
  list: (params) => apiClient.get('/logs', { params }).then((r) => r.data),
  groups: (params) => apiClient.get('/logs/groups', { params }).then((r) => r.data),
  get: (logId) => apiClient.get(`/logs/${logId}`).then((r) => r.data),
};

export const anomaliesApi = {
  detect: (fileId) => apiClient.post(`/anomalies/detect/${fileId}`).then((r) => r.data),
  list: (params) => apiClient.get('/anomalies', { params }).then((r) => r.data),
  get: (anomalyId) => apiClient.get(`/anomalies/${anomalyId}`).then((r) => r.data),
};

export const incidentsApi = {
  list: (params) => apiClient.get('/incidents', { params }).then((r) => r.data),
  get: (incidentId) => apiClient.get(`/incidents/${incidentId}`).then((r) => r.data),
  update: (incidentId, payload) => apiClient.patch(`/incidents/${incidentId}`, payload).then((r) => r.data),
  explain: (incidentId) => apiClient.post(`/incidents/${incidentId}/explain`).then((r) => r.data),
};

export const analyticsApi = {
  overview: (params) => apiClient.get('/analytics/overview', { params }).then((r) => r.data),
  trends: (params) => apiClient.get('/analytics/trends', { params }).then((r) => r.data),
  severity: (params) => apiClient.get('/analytics/severity', { params }).then((r) => r.data),
};

export const reportsApi = {
  list: () => apiClient.get('/reports').then((r) => r.data),
  generate: (incidentId) => apiClient.get(`/reports/${incidentId}?regenerate=true`).then((r) => r.data),
  downloadBlob: (incidentId) =>
    apiClient
      .get(`/reports/${incidentId}/download`, { responseType: 'blob' })
      .then((r) => r.data),
};

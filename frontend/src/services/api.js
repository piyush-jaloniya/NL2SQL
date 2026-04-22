import axios from 'axios';

const BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

const api = axios.create({
  baseURL: BASE_URL,
  headers: { 'Content-Type': 'application/json' },
  timeout: 60000,
});

// Attach JWT token to every request
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('nl2sql_token');
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

// Global error handling
api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      localStorage.removeItem('nl2sql_token');
      window.location.href = '/login';
    }
    return Promise.reject(err);
  }
);

// ── Auth ──────────────────────────────────────────────────────────────────────

export const authApi = {
  register: (email, password) =>
    api.post('/api/auth/register', { email, password }),
  login: (email, password) => {
    const form = new URLSearchParams();
    form.append('username', email);
    form.append('password', password);
    return api.post('/api/auth/login', form, {
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    });
  },
  refresh: () => api.post('/api/auth/refresh'),
  me: ()      => api.get('/api/auth/me'),
};

// ── Connections ───────────────────────────────────────────────────────────────

export const connectionsApi = {
  list: () => api.get('/api/connections/'),
  create: (data) => api.post('/api/connections/', data),
  test: (id) => api.post(`/api/connections/${id}/test`),
  getSchema: (id) => api.get(`/api/connections/${id}/schema`),
  delete: (id) => api.delete(`/api/connections/${id}`),
};

// ── Query ─────────────────────────────────────────────────────────────────────

export const queryApi = {
  ask: (connectionId, naturalQuery, sessionId = null) =>
    api.post('/api/query/ask', {
      connection_id: connectionId,
      natural_query: naturalQuery,
      session_id: sessionId,
    }),
  clarify: (connectionId, originalQuery, clarification, sessionId) =>
    api.post('/api/query/clarify', {
      connection_id: connectionId,
      original_query: originalQuery,
      clarification,
      session_id: sessionId,
    }),
  refine: (connectionId, refinement, sessionId) =>
    api.post('/api/query/refine', {
      connection_id: connectionId,
      refinement,
      session_id: sessionId,
    }),
  runSQL: (connectionId, sql) =>
    api.post('/api/query/run-sql', { connection_id: connectionId, sql }),
  explain: (connectionId, sql) =>
    api.post('/api/query/explain', { connection_id: connectionId, sql }),
  optimize: (connectionId, sql) =>
    api.post('/api/query/optimize', { connection_id: connectionId, sql }),
  validate: (sql) => api.post('/api/query/validate', { sql }),
  /** PHASE 2: Clear server-side session history (new session button) */
  deleteSession: (sessionId) => api.delete('/api/query/session/' + sessionId),
  save: (historyId, name) =>
    api.post('/api/query/save', { history_id: historyId, name }),
};

// ── History ───────────────────────────────────────────────────────────────────

export const historyApi = {
  list: (params = {}) => api.get('/api/history/', { params }),
  saved: () => api.get('/api/history/saved'),
  save: (id, name) => api.post(`/api/history/${id}/save`, { name }),
  unsave: (id) => api.delete(`/api/history/${id}/save`),
  clear: (type) => api.delete('/api/history/', { params: { type } }),
};

// ── Analytics ─────────────────────────────────────────────────────────────────

export const analyticsApi = {
  stats: () => api.get('/api/analytics/stats'),
  errors: () => api.get('/api/analytics/errors'),
};

// ── Dashboards ────────────────────────────────────────────────────────────────
export const dashboardsApi = {
  list: () => api.get('/api/dashboards/'),
  create: (data) => api.post('/api/dashboards/', data),
  update: (id, data) => api.put(`/api/dashboards/${id}`, data),
  delete: (id) => api.delete(`/api/dashboards/${id}`),
};

export default api;

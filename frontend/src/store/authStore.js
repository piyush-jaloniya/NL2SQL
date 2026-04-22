import { create } from 'zustand';
import { authApi } from '../services/api';

const TOKEN_KEY = 'nl2sql_token';
const USER_KEY  = 'nl2sql_user';

function scheduleRefresh(setState, getState) {
  const token = localStorage.getItem(TOKEN_KEY);
  if (!token) return;
  try {
    const payload = JSON.parse(atob(token.split('.')[1]));
    const expiresIn = payload.exp * 1000 - Date.now();
    const refreshIn = Math.max(expiresIn - 5 * 60 * 1000, 60 * 1000);
    setTimeout(async () => {
      try {
        const { data } = await authApi.refresh();
        localStorage.setItem(TOKEN_KEY, data.access_token);
        setState({ token: data.access_token });
        scheduleRefresh(setState, getState);
      } catch { getState().logout(); }
    }, refreshIn);
  } catch { /* invalid token */ }
}

const useAuthStore = create((set, get) => ({
  token: localStorage.getItem(TOKEN_KEY) || null,
  user:  JSON.parse(localStorage.getItem(USER_KEY) || 'null'),
  loading: false,
  error: null,
  isAuthenticated: () => !!localStorage.getItem(TOKEN_KEY),

  login: async (email, password) => {
    set({ loading: true, error: null });
    try {
      const { data } = await authApi.login(email, password);
      const user = { id: data.user_id, email: data.email };
      localStorage.setItem(TOKEN_KEY, data.access_token);
      localStorage.setItem(USER_KEY, JSON.stringify(user));
      set({ token: data.access_token, user, loading: false });
      scheduleRefresh(set, get);
      return { ok: true };
    } catch (err) {
      const msg = err.response?.data?.detail || 'Login failed. Check your credentials.';
      set({ error: msg, loading: false });
      return { ok: false, error: msg };
    }
  },

  register: async (email, password) => {
    set({ loading: true, error: null });
    try {
      await authApi.register(email, password);
      set({ loading: false });
      return { ok: true };
    } catch (err) {
      const msg = err.response?.data?.detail || 'Registration failed.';
      set({ error: msg, loading: false });
      return { ok: false, error: msg };
    }
  },

  logout: () => {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
    set({ token: null, user: null });
    window.location.href = '/login';
  },

  clearError: () => set({ error: null }),
}));

if (localStorage.getItem(TOKEN_KEY)) {
  scheduleRefresh(useAuthStore.setState, useAuthStore.getState);
}

export default useAuthStore;

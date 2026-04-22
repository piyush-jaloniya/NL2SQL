/**
 * Query store — global state for the query workspace.
 *
 * PHASE 2 H2 / H7: Rate limit state moved here so both Dashboard and useQuery
 * can read/write it without circular hook dependencies.
 * useRateLimit.js now only handles the countdown timer side-effect.
 */
import { create } from 'zustand';
import { persist } from 'zustand/middleware';

const useQueryStore = create(
  persist(
    (set, get) => ({
  // ── Connection ──────────────────────────────────────────────────────────────
  activeConnectionId: null,
  setActiveConnectionId: (id) => set({ activeConnectionId: id }),

  // ── Query state ─────────────────────────────────────────────────────────────
  isLoading: false,
  result: null,
  error: null,

  // ── Clarification flow ───────────────────────────────────────────────────────
  needsClarification: false,
  clarificationQuestion: null,
  originalQuery: null,

  // ── Session ──────────────────────────────────────────────────────────────────
  sessionId: null,

  // ── Manual SQL editor ────────────────────────────────────────────────────────
  manualMode: false,
  manualSQL: '',
  setManualMode: (v) => set({ manualMode: v }),
  setManualSQL: (sql) => set({ manualSQL: sql }),

  // ── SQL viewer toggle ─────────────────────────────────────────────────────────
  showSQL: false,
  toggleShowSQL: () => set((s) => ({ showSQL: !s.showSQL })),

  // ── Rate limiting (PHASE 2 H2/H7) ────────────────────────────────────────────
  // Tracks client-side query count + rate-limit state so the rate meter and
  // banner in Dashboard always reflect reality.
  queriesUsed: 0,
  rateLimited: false,
  rateLimitCountdown: 0,
  incrementQueriesUsed: () => set((s) => ({ queriesUsed: s.queriesUsed + 1 })),
  setRateLimited: (limited, countdown = 60) =>
    set({ rateLimited: limited, rateLimitCountdown: countdown }),
  clearRateLimit: () => set({ rateLimited: false, rateLimitCountdown: 0 }),

  // ── Actions ───────────────────────────────────────────────────────────────────
  setLoading: (v) => set({ isLoading: v, error: null }),

  setResult: (result) =>
    set({
      result,
      isLoading:             false,
      error:                 null,
      needsClarification:    false,
      clarificationQuestion: null,
      originalQuery:         result?.natural_query || null,
      manualSQL:             result?.sql || '',
      showSQL:               false,
    }),

  setClarification: (question, originalQuery, sessionId) =>
    set({
      needsClarification:    true,
      clarificationQuestion: question,
      originalQuery,
      sessionId,
      isLoading:             false,
      error:                 null,
    }),

  setError: (msg) => set({ error: msg, isLoading: false }),

  setSessionId: (id) => set({ sessionId: id }),

  clearResult: () =>
    set({
      result:                null,
      error:                 null,
      isLoading:             false,
      needsClarification:    false,
      clarificationQuestion: null,
      originalQuery:         null,
      showSQL:               false,
    }),

  // ── Explain / optimize panels ─────────────────────────────────────────────────
  explanation: null,
  optimizations: null,
  setExplanation: (v) => set({ explanation: v }),
  setOptimizations: (v) => set({ optimizations: v }),
  clearPanels: () => set({ explanation: null, optimizations: null }),
    }),
    {
      name: 'nl2sql-workspace',
      partialize: (state) => ({
        activeConnectionId: state.activeConnectionId,
        sessionId: state.sessionId,
        manualSQL: state.manualSQL,
        manualMode: state.manualMode
      }),
    }
  )
);

export default useQueryStore;

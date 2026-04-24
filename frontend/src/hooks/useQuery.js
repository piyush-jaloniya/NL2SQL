/**
 * useQuery — wires all query actions to the store.
 *
 * PHASE 2 H2: Rate-limit state is now written to queryStore so every
 * subscriber (Dashboard rate meter, RateLimitBanner) reacts automatically.
 *
 *   - Successful query   → incrementQueriesUsed()
 *   - 429 response       → setRateLimited(true, retryAfter)
 *
 * This replaces the old approach of passing callbacks through prop drilling.
 */
import { useCallback } from 'react';
import toast from 'react-hot-toast';
import { queryApi } from '../services/api';
import useQueryStore from '../store/queryStore';

export default function useQuery() {
  const store = useQueryStore();

  // ── Helper: handle rate-limit response ─────────────────────────────────────
  const handleError = useCallback((err) => {
    if (err.response?.status === 429) {
      const retryAfter = parseInt(err.response.headers?.['retry-after'] || '60', 10);
      store.setRateLimited(true, retryAfter);
      toast.error(`Rate limit reached — try again in ${retryAfter}s`);
    } else {
      const status = err.response?.status;
      const retryAfter = parseInt(err.response?.headers?.['retry-after'] || '20', 10);
      const raw = err.response?.data?.detail || 'Request failed';
      const lower = String(raw).toLowerCase();

      const isTransientLlm =
        status === 503 ||
        ((status === 502 || status === 500) &&
          (lower.includes('high demand') ||
            lower.includes('temporarily unavailable') ||
            lower.includes('rate-limited') ||
            lower.includes('out of quota') ||
            lower.includes('quota')));

      const msg = isTransientLlm
        ? `AI service is busy right now. Please retry in about ${retryAfter}s, or use Open SQL editor for manual SQL.`
        : raw;

      store.setError(msg);
      toast.error(msg);
    }
  }, [store]);

  // ── ask ────────────────────────────────────────────────────────────────────
  const ask = useCallback(async (naturalQuery) => {
    if (!store.activeConnectionId) {
      toast.error('Select a database connection first');
      return;
    }
    store.setLoading(true);
    store.clearPanels();
    try {
      const { data } = await queryApi.ask(
        store.activeConnectionId, naturalQuery, store.sessionId
      );
      store.incrementQueriesUsed();
      if (data.status === 'needs_clarification') {
        store.setClarification(data.clarification_question, naturalQuery, data.session_id);
      } else {
        data.natural_query = naturalQuery;
        store.setResult(data);
        store.setSessionId(data.session_id);
      }
    } catch (err) {
      handleError(err);
    }
  }, [store, handleError]);

  // ── clarify ────────────────────────────────────────────────────────────────
  const clarify = useCallback(async (answer) => {
    store.setLoading(true);
    try {
      const { data } = await queryApi.clarify(
        store.activeConnectionId,
        store.originalQuery,
        answer,
        store.sessionId,
      );
      store.incrementQueriesUsed();
      data.natural_query = `${store.originalQuery} (clarified: ${answer})`;
      store.setResult(data);
      store.setSessionId(data.session_id);
    } catch (err) {
      handleError(err);
    }
  }, [store, handleError]);

  // ── refine ─────────────────────────────────────────────────────────────────
  const refine = useCallback(async (refinement) => {
    if (!store.sessionId) { toast.error('Start a new query first'); return; }
    store.setLoading(true);
    store.clearPanels();
    try {
      const { data } = await queryApi.refine(
        store.activeConnectionId, refinement, store.sessionId
      );
      store.incrementQueriesUsed();
      data.natural_query = refinement;
      store.setResult(data);
    } catch (err) {
      handleError(err);
    }
  }, [store, handleError]);

  // ── runSQL ─────────────────────────────────────────────────────────────────
  const runSQL = useCallback(async (sql) => {
    store.setLoading(true);
    store.clearPanels();
    try {
      const { data } = await queryApi.runSQL(store.activeConnectionId, sql);
      store.incrementQueriesUsed();
      data.natural_query = "Manual SQL Execution";
      store.setResult(data);
    } catch (err) {
      handleError(err);
    }
  }, [store, handleError]);

  // ── explainCurrent ─────────────────────────────────────────────────────────
  const explainCurrent = useCallback(async () => {
    if (!store.result?.sql) return;
    try {
      const { data } = await queryApi.explain(store.activeConnectionId, store.result.sql);
      store.setExplanation(data.explanation);
    } catch {
      toast.error('Could not explain this query');
    }
  }, [store]);

  // ── optimizeCurrent ────────────────────────────────────────────────────────
  const optimizeCurrent = useCallback(async () => {
    if (!store.result?.sql) return;
    try {
      const { data } = await queryApi.optimize(store.activeConnectionId, store.result.sql);
      store.setOptimizations(data.suggestions);
    } catch {
      toast.error('Could not analyse optimisations');
    }
  }, [store]);

  // ── replayQuery ────────────────────────────────────────────────────────────
  // Loads SQL into the manual editor (navigation to / is handled by callers).
  const replayQuery = useCallback((naturalQuery, sql) => {
    if (sql) {
      store.setManualMode(true);
      store.setManualSQL(sql);
    } else {
      return ask(naturalQuery);
    }
  }, [store, ask]);

  return {
    ask, clarify, refine, runSQL,
    explainCurrent, optimizeCurrent, replayQuery,
    store,
  };
}

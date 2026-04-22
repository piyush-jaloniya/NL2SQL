/**
 * Dashboard — main query workspace.
 *
 * PHASE 2 H2: Rate limit state read from queryStore (which useQuery.js writes
 * to on 429 responses). useRateLimit is no longer needed here. The
 * RateLimitBanner and usage meter both update automatically when useQuery
 * receives a 429.
 *
 * The countdown timer for the RateLimitBanner is handled inline with a
 * useEffect so the component doesn't need the separate useRateLimit hook.
 */
import { useState, useEffect } from 'react';
import { ChevronLeft, ChevronRight, Database, Table2, History as HistoryIcon, Code2, X } from 'lucide-react';
import QueryInputBox     from '../components/query/QueryInputBox';
import ClarificationModal from '../components/query/ClarificationModal';
import SQLViewer          from '../components/query/SQLViewer';
import ManualSQLEditor   from '../components/query/ManualSQLEditor';
import { ExplainPanel, OptimizePanel } from '../components/query/ExplainPanel';
import ResultsPanel      from '../components/results/ResultsPanel';
import { RateLimitBanner } from '../components/layout/RateLimitBanner';
import SchemaExplorer    from '../components/schema/SchemaExplorer';
import ConnectionManager from '../components/schema/ConnectionManager';
import useQueryStore     from '../store/queryStore';
import useQuery          from '../hooks/useQuery';

const MAX_PER_MINUTE = 20;

function ConnectionPrompt({ onClick }) {
  const { activeConnectionId } = useQueryStore();
  if (activeConnectionId) return null;
  return (
    <div
      onClick={onClick}
      className="card p-6 border-2 border-dashed border-blue-200 bg-blue-50/50 cursor-pointer hover:border-blue-400 hover:bg-blue-50 transition-all text-center group"
    >
      <Database className="w-7 h-7 text-blue-400 mx-auto mb-2 group-hover:text-blue-600 transition-colors" />
      <p className="text-sm font-semibold text-blue-700">Connect a database to get started</p>
      <p className="text-xs text-blue-500 mt-1">Click to add your first connection</p>
    </div>
  );
}

export default function Dashboard({ connOpen, setConnOpen }) {
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [rateBannerDismissed, setRateBannerDismissed] = useState(false);

  // Read rate-limit state from queryStore (written by useQuery on 429)
  const {
    result, needsClarification, manualMode, setManualMode,
    queriesUsed, rateLimited, rateLimitCountdown, clearRateLimit, originalQuery
  } = useQueryStore();
  const { runSQL } = useQuery();

  // Live countdown: tick every second while rate-limited
  const [countdown, setCountdown] = useState(0);
  useEffect(() => {
    if (!rateLimited) { setCountdown(0); return; }
    setCountdown(rateLimitCountdown);
    const id = setInterval(() => {
      setCountdown(prev => {
        if (prev <= 1) {
          clearInterval(id);
          clearRateLimit();
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => clearInterval(id);
  }, [rateLimited, rateLimitCountdown, clearRateLimit]);

  // Re-show banner on new rate-limit event
  useEffect(() => {
    if (rateLimited) setRateBannerDismissed(false);
  }, [rateLimited]);

  const remaining      = Math.max(0, MAX_PER_MINUTE - queriesUsed);
  const usagePct       = Math.min(100, (queriesUsed / MAX_PER_MINUTE) * 100);
  const meterColor     = usagePct >= 80 ? 'bg-red-500' : usagePct >= 60 ? 'bg-amber-500' : 'bg-green-500';

  return (
    <div className="flex flex-1 overflow-hidden h-full">

      {/* ── Left sidebar ──────────────────────────────────────────────────── */}
      <aside
        className="flex flex-col border-r border-slate-800 bg-slate-900 flex-shrink-0 transition-all duration-200"
        style={{ width: sidebarOpen ? 260 : 44 }}
      >
        <div className="flex items-center border-b border-slate-800 px-3 py-2 flex-shrink-0 h-[46px]">
          {sidebarOpen && (
            <div className="flex items-center gap-1.5 text-xs font-medium text-slate-200">
              <Table2 className="w-3.5 h-3.5 text-blue-400" />
              Schema Explorer
            </div>
          )}
          <button
            onClick={() => setSidebarOpen(o => !o)}
            className="ml-auto p-1.5 rounded-lg text-slate-400 hover:bg-slate-800 transition-colors flex-shrink-0"
            title={sidebarOpen ? 'Collapse' : 'Expand'}
          >
            {sidebarOpen ? <ChevronLeft className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
          </button>
        </div>

        {sidebarOpen && (
          <div className="flex-1 overflow-hidden">
            <div className="pt-2 h-full overflow-hidden flex flex-col">
              <SchemaExplorer />
            </div>
          </div>
        )}
      </aside>

      {/* ── Main workspace ─────────────────────────────────────────────────── */}
      <main className="flex-1 flex overflow-hidden bg-slate-50">
        
        {/* Chat Column */}
        <div className="w-full max-w-[600px] border-r border-slate-200 flex flex-col bg-white overflow-y-auto">
          <div className="p-4 space-y-6 flex-1 flex flex-col">
            <ConnectionPrompt onClick={() => setConnOpen(true)} />
            
            {/* User Query Bubble */}
            {originalQuery && (
              <div className="flex justify-end fade-in mt-auto">
                 <div className="bg-blue-600 text-white rounded-2xl rounded-tr-md px-4 py-2.5 max-w-[85%] text-sm shadow-sm">
                   {originalQuery}
                 </div>
              </div>
            )}
            
            {/* AI Response Bubble */}
            {result && (
              <div className="flex justify-start fade-in">
                 <div className="bg-white border border-slate-200 rounded-2xl rounded-tl-md shadow-sm p-4 max-w-[95%] text-sm space-y-3 w-full">
                   <p className="text-slate-700 font-medium">Here is the SQL query generated for your request:</p>
                   {!manualMode && result?.sql && <SQLViewer sqlText={result.sql} />}
                 </div>
              </div>
            )}

            {/* Input Box */}
            <div className="mt-auto pt-4">
              <QueryInputBox />
            </div>

            {needsClarification && <ClarificationModal />}
          </div>
        </div>

        {/* Results Column */}
        <div className="flex-1 overflow-y-auto p-6 space-y-4">
          {rateLimited && !rateBannerDismissed && (
            <RateLimitBanner
              countdown={countdown}
              onDismiss={() => setRateBannerDismissed(true)}
            />
          )}

          <div className="flex items-center gap-2">
            <button
              onClick={() => setManualMode(!manualMode)}
              className={`btn btn-sm gap-1.5 ${manualMode ? 'btn-primary' : 'bg-white border border-slate-200 text-slate-700 hover:bg-slate-50 shadow-sm rounded-xl transition-colors'}`}
            >
              <Code2 className="w-3.5 h-3.5" />
              {manualMode ? 'Close SQL editor' : 'Open SQL editor'}
            </button>

            {queriesUsed > 0 && (
              <div className="ml-auto flex items-center gap-2 bg-white px-3 py-1.5 rounded-xl border border-slate-200 shadow-sm" title={`${remaining} queries remaining this minute`}>
                <div className="w-16 h-1.5 bg-slate-100 rounded-full overflow-hidden">
                  <div
                    className={`h-full rounded-full transition-all duration-500 ${meterColor}`}
                    style={{ width: `${usagePct}%` }}
                  />
                </div>
                <span className="text-xs text-slate-500 font-medium">{remaining}/{MAX_PER_MINUTE}/min</span>
              </div>
            )}
          </div>

          {manualMode && <ManualSQLEditor onClose={() => setManualMode(false)} />}

          <ExplainPanel />
          <OptimizePanel />
          <ResultsPanel />
        </div>
      </main>

      {/* ── Connection drawer ───────────────────────────────────────────────── */}
      {connOpen && (
        <>
          <div className="fixed inset-0 bg-black/20 z-30" onClick={() => setConnOpen(false)} />
          <aside className="fixed right-0 top-0 bottom-0 w-96 bg-white border-l border-slate-200 z-40 flex flex-col shadow-2xl">
            <div className="flex items-center justify-between px-5 py-4 border-b border-slate-100 flex-shrink-0">
              <div className="flex items-center gap-2">
                <Database className="w-4 h-4 text-blue-500" />
                <h2 className="font-semibold text-slate-900 text-sm">Database connections</h2>
              </div>
              <button onClick={() => setConnOpen(false)} className="btn-icon p-1.5 text-slate-400">
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto p-4">
              <ConnectionManager onClose={() => setConnOpen(false)} />
            </div>
          </aside>
        </>
      )}
    </div>
  );
}

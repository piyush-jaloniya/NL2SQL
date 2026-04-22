import { useState, useRef, useCallback } from 'react';
import { Send, Zap } from 'lucide-react';
import useQueryStore from '../../store/queryStore';
import useQuery from '../../hooks/useQuery';
import SessionIndicator from './SessionIndicator';

const EXAMPLES = [
  'Show top 10 artists by albums', 'Total revenue by country',
  'Tracks longer than 5 minutes', 'Monthly sales trends',
  'Customers by country', 'Which genre has the most tracks?',
];

export default function QueryInputBox() {
  const [input,      setInput]      = useState('');
  const [refinement, setRefinement] = useState('');
  const [showRefine, setShowRefine] = useState(false);
  const textRef  = useRef(null);
  const refRef   = useRef(null);
  const { ask, refine } = useQuery();
  const { isLoading, result, sessionId, activeConnectionId } = useQueryStore();

  const submit = useCallback(async () => {
    const q = input.trim();
    if (!q || isLoading) return;
    await ask(q);
    setInput('');
  }, [input, isLoading, ask]);

  const applyRefine = useCallback(async () => {
    const r = refinement.trim();
    if (!r || isLoading) return;
    await refine(r);
    setRefinement('');
    setShowRefine(false);
  }, [refinement, isLoading, refine]);

  const hotkey = (e, fn) => { if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) { e.preventDefault(); fn(); } };

  return (
    <div className="space-y-2.5">
      <SessionIndicator />

      <div className="card p-3">
        <div className="relative">
          <textarea
            ref={textRef}
            value={input}
            onChange={e => setInput(e.target.value)}
            onKeyDown={e => hotkey(e, submit)}
            placeholder={!activeConnectionId ? 'Connect a database first…' : sessionId ? 'Ask a follow-up or start fresh…' : 'Ask anything about your data… (⌘+Enter)'}
            disabled={isLoading || !activeConnectionId}
            rows={3}
            className="w-full resize-none bg-transparent text-sm text-slate-900 placeholder-slate-400 outline-none pr-12 leading-relaxed disabled:opacity-50"
            style={{ minHeight: 72 }}
          />
          <button
            onClick={submit}
            disabled={isLoading || !input.trim() || !activeConnectionId}
            className="absolute bottom-1 right-1 p-2 rounded-lg bg-blue-600 text-white hover:bg-blue-700 disabled:opacity-40 disabled:cursor-not-allowed transition-all shadow-sm"
            title="Run (⌘+Enter)"
          >
            {isLoading
              ? <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
              : <Send className="w-4 h-4" />}
          </button>
        </div>

        {!result && !isLoading && activeConnectionId && (
          <div className="mt-3 flex flex-wrap gap-1.5">
            {EXAMPLES.map(q => (
              <button key={q} onClick={() => { setInput(q); textRef.current?.focus(); }}
                className="text-xs px-2.5 py-1 rounded-full border border-slate-200 text-slate-500 hover:border-blue-300 hover:text-blue-600 hover:bg-blue-50 transition-all">
                {q}
              </button>
            ))}
          </div>
        )}
      </div>

      {result && sessionId && (
        !showRefine ? (
          <button onClick={() => { setShowRefine(true); setTimeout(() => refRef.current?.focus(), 50); }}
            className="btn btn-ghost btn-sm text-slate-500 gap-1.5 hover:text-blue-600">
            <Zap className="w-3.5 h-3.5" /> Refine this result
          </button>
        ) : (
          <div className="card p-3 border border-blue-200 bg-blue-50/30">
            <div className="flex items-center gap-1.5 mb-2">
              <Zap className="w-3.5 h-3.5 text-blue-500" />
              <span className="text-xs font-medium text-blue-700">Refine</span>
              <span className="text-xs text-blue-400">— context preserved from previous result</span>
            </div>
            <div className="flex gap-2">
              <input ref={refRef} type="text" value={refinement}
                onChange={e => setRefinement(e.target.value)}
                onKeyDown={e => { if (e.key === 'Enter') applyRefine(); if (e.key === 'Escape') { setShowRefine(false); setRefinement(''); } }}
                placeholder='"Only last 3 months" · "Add customer name" · "Sort by revenue desc"'
                className="input flex-1 text-sm border-blue-200" />
              <button onClick={applyRefine} disabled={!refinement.trim() || isLoading} className="btn btn-primary btn-sm gap-1.5">
                {isLoading ? <div className="w-3.5 h-3.5 border-2 border-white border-t-transparent rounded-full animate-spin" /> : <Zap className="w-3.5 h-3.5" />} Apply
              </button>
              <button onClick={() => { setShowRefine(false); setRefinement(''); }} className="btn btn-ghost btn-sm text-slate-500">Cancel</button>
            </div>
          </div>
        )
      )}
    </div>
  );
}

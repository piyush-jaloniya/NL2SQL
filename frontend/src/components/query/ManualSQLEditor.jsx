import { useEffect, useRef, useState } from 'react';
import { EditorView, basicSetup } from 'codemirror';
import { sql } from '@codemirror/lang-sql';
import { oneDark } from '@codemirror/theme-one-dark';
import { Play, CheckCircle, XCircle, Code2, X, AlertTriangle } from 'lucide-react';
import { queryApi } from '../../services/api';
import useQuery from '../../hooks/useQuery';
import useQueryStore from '../../store/queryStore';

const EDITOR_THEME = EditorView.theme({
  '&': { fontSize: '13px', height: '100%' },
  '.cm-content': { fontFamily: "'JetBrains Mono', monospace", padding: '12px' },
  '.cm-gutters': { minWidth: '40px', borderRight: '1px solid #2d3748' },
  '.cm-activeLineGutter': { backgroundColor: '#1a2332' },
  '.cm-scroller': { overflow: 'auto', minHeight: '160px', maxHeight: '400px' },
});

function ValidationFeedback({ result }) {
  if (!result) return null;
  return result.valid ? (
    <div className="flex items-center gap-2 text-xs text-green-600 bg-green-50 border border-green-200 px-3 py-2 rounded-lg">
      <CheckCircle className="w-3.5 h-3.5 flex-shrink-0" />
      SQL is safe and valid
      {result.safe_sql?.includes('LIMIT') && ' · LIMIT auto-applied'}
    </div>
  ) : (
    <div className="flex items-start gap-2 text-xs text-red-600 bg-red-50 border border-red-200 px-3 py-2 rounded-lg">
      <XCircle className="w-3.5 h-3.5 flex-shrink-0 mt-0.5" />
      <span>{result.error}</span>
    </div>
  );
}

export default function ManualSQLEditor({ onClose }) {
  const editorRef    = useRef(null);
  const viewRef      = useRef(null);
  const [validation, setValidation]   = useState(null);
  const [isValidating, setIsValidating] = useState(false);
  const { runSQL }                    = useQuery();
  const { isLoading, manualSQL }      = useQueryStore();

  // Mount CodeMirror once on component init
  useEffect(() => {
    if (!editorRef.current) return;
    viewRef.current = new EditorView({
      doc: manualSQL || '-- Type your SQL here\nSELECT ',
      extensions: [basicSetup, sql(), oneDark, EDITOR_THEME, EditorView.lineWrapping],
      parent: editorRef.current,
    });
    return () => viewRef.current?.destroy();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  // H3 FIX: Sync editor when manualSQL in the store changes externally.
  // replayQuery() calls store.setManualSQL(sql) but the editor was mounted
  // once with empty deps and never receives those updates.
  // This effect dispatches a document-replace transaction when the store
  // value diverges from what CodeMirror currently shows.
  useEffect(() => {
    if (!viewRef.current || !manualSQL) return;
    const current = viewRef.current.state.doc.toString();
    if (current !== manualSQL) {
      viewRef.current.dispatch({
        changes: { from: 0, to: current.length, insert: manualSQL },
      });
    }
  }, [manualSQL]);

  const getSQL = () => viewRef.current?.state.doc.toString() || '';

  const handleValidate = async () => {
    const sqlText = getSQL().trim();
    if (!sqlText) return;
    setIsValidating(true);
    setValidation(null);
    try {
      const { data } = await queryApi.validate(sqlText);
      setValidation(data);
    } catch (err) {
      setValidation({ valid: false, error: err.response?.data?.detail || 'Validation failed' });
    } finally {
      setIsValidating(false);
    }
  };

  const handleRun = async () => {
    const sqlText = getSQL().trim();
    if (!sqlText) return;
    await runSQL(sqlText);
  };

  const handleKeyDown = (e) => {
    if ((e.metaKey || e.ctrlKey) && e.key === 'Enter') { e.preventDefault(); handleRun(); }
    if ((e.metaKey || e.ctrlKey) && e.key === 'k')     { e.preventDefault(); handleValidate(); }
  };

  return (
    <div className="card overflow-hidden fade-in" onKeyDown={handleKeyDown}>
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-2.5 bg-slate-900 border-b border-slate-700">
        <div className="flex items-center gap-2">
          <div className="flex gap-1">
            <div className="w-3 h-3 rounded-full bg-red-500/70" />
            <div className="w-3 h-3 rounded-full bg-amber-500/70" />
            <div className="w-3 h-3 rounded-full bg-green-500/70" />
          </div>
          <Code2 className="w-3.5 h-3.5 text-slate-400" />
          <span className="text-xs font-mono text-slate-400">Manual SQL editor</span>
        </div>
        <div className="flex items-center gap-1">
          <span className="text-xs text-slate-500 mr-2 hidden sm:block">⌘K validate · ⌘↵ run</span>
          <button onClick={handleValidate} disabled={isValidating}
            className="btn btn-sm text-xs text-slate-300 hover:text-white hover:bg-slate-700 gap-1 border border-slate-600 bg-transparent">
            {isValidating
              ? <div className="w-3 h-3 border border-slate-400 border-t-white rounded-full animate-spin" />
              : <CheckCircle className="w-3 h-3" />}
            Validate
          </button>
          <button onClick={handleRun} disabled={isLoading}
            className="btn btn-sm text-xs bg-green-600 text-white hover:bg-green-500 gap-1 border-none">
            {isLoading
              ? <div className="w-3 h-3 border-2 border-white border-t-transparent rounded-full animate-spin" />
              : <Play className="w-3 h-3" />}
            Run
          </button>
          <button onClick={onClose} className="btn-icon p-1.5 text-slate-400 hover:text-white hover:bg-slate-700">
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* Editor */}
      <div ref={editorRef} className="bg-slate-950" />

      {/* Validation result */}
      {validation && (
        <div className="px-3 py-2.5 border-t border-slate-200 bg-white">
          <ValidationFeedback result={validation} />
        </div>
      )}

      {/* Hint bar */}
      <div className="px-4 py-2 bg-slate-50 border-t border-slate-100 flex items-center gap-2">
        <AlertTriangle className="w-3 h-3 text-amber-500 flex-shrink-0" />
        <span className="text-xs text-slate-500">
          Only SELECT queries are permitted. INSERT, UPDATE, DELETE, and DDL are blocked automatically.
        </span>
      </div>
    </div>
  );
}

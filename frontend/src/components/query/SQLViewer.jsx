import { useEffect, useRef, useState } from 'react';
import { EditorView, basicSetup } from 'codemirror';
import { sql } from '@codemirror/lang-sql';
import { oneDark } from '@codemirror/theme-one-dark';
import { Copy, Play, BookOpen, Zap, Check } from 'lucide-react';
import toast from 'react-hot-toast';
import useQueryStore from '../../store/queryStore';
import useQuery from '../../hooks/useQuery';

export default function SQLViewer({ sqlText, editable = false, onRun }) {
  const editorRef = useRef(null);
  const viewRef = useRef(null);
  const [copied, setCopied] = useState(false);
  const { explainCurrent, optimizeCurrent } = useQuery();

  useEffect(() => {
    if (!editorRef.current) return;
    if (viewRef.current) viewRef.current.destroy();

    viewRef.current = new EditorView({
      doc: sqlText || '',
      extensions: [
        basicSetup,
        sql(),
        oneDark,
        EditorView.lineWrapping,
        EditorView.editable.of(editable),
        EditorView.theme({
          '&': { borderRadius: '0.5rem', fontSize: '12.5px' },
          '.cm-content': { padding: '12px', fontFamily: "'JetBrains Mono', monospace" },
          '.cm-gutters': { borderRadius: '0.5rem 0 0 0.5rem', minWidth: '36px' },
          '.cm-scroller': { maxHeight: '300px', overflow: 'auto' },
        }),
      ],
      parent: editorRef.current,
    });

    return () => viewRef.current?.destroy();
  }, [sqlText]);

  const getEditorSQL = () => viewRef.current?.state.doc.toString() || sqlText;

  const copy = () => {
    navigator.clipboard.writeText(sqlText || '');
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
    toast.success('SQL copied');
  };

  if (!sqlText) return null;

  return (
    <div className="relative group bg-slate-50 border border-slate-200 rounded-lg p-5 font-mono text-xs">
      {/* Hover actions */}
      <div className="absolute top-3 right-3 flex items-center gap-1.5 opacity-0 group-hover:opacity-100 transition-opacity z-10 bg-white/80 backdrop-blur-sm p-1 rounded-lg border border-slate-200 shadow-sm">
        <button onClick={copy} className="btn-icon p-1.5 text-slate-500 hover:text-blue-600 hover:bg-slate-100 transition-colors" title="Copy SQL">
          {copied ? <Check className="w-3.5 h-3.5 text-green-500" /> : <Copy className="w-3.5 h-3.5" />}
        </button>

        {editable && onRun && (
          <button
            onClick={() => onRun(getEditorSQL())}
            className="btn-icon p-1.5 text-slate-500 hover:text-green-600 hover:bg-green-50 transition-colors"
            title="Run SQL"
          >
            <Play className="w-3.5 h-3.5" />
          </button>
        )}

        <button
          onClick={explainCurrent}
          className="btn-icon p-1.5 text-slate-500 hover:text-blue-600 hover:bg-slate-100 transition-colors"
          title="Explain this SQL"
        >
          <BookOpen className="w-3.5 h-3.5" />
        </button>

        <button
          onClick={optimizeCurrent}
          className="btn-icon p-1.5 text-slate-500 hover:text-blue-600 hover:bg-slate-100 transition-colors"
          title="Suggest optimizations"
        >
          <Zap className="w-3.5 h-3.5" />
        </button>
      </div>

      {/* Editor */}
      <div ref={editorRef} />
    </div>
  );
}

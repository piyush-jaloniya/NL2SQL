import { BookOpen, Zap, AlertTriangle, TrendingUp, X } from 'lucide-react';
import useQueryStore from '../../store/queryStore';

export function ExplainPanel() {
  const { explanation, setExplanation } = useQueryStore();
  if (!explanation) return null;

  return (
    <div className="card p-4 border-l-4 border-blue-400 fade-in">
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-2 mb-2">
          <BookOpen className="w-4 h-4 text-blue-500 flex-shrink-0" />
          <span className="text-xs font-semibold text-blue-600 uppercase tracking-wide">SQL explanation</span>
        </div>
        <button onClick={() => setExplanation(null)} className="btn-icon p-1 text-slate-400">
          <X className="w-3.5 h-3.5" />
        </button>
      </div>
      <p className="text-sm text-slate-700 leading-relaxed whitespace-pre-line">{explanation}</p>
    </div>
  );
}

const SEVERITY_COLORS = {
  high:   'border-red-400 bg-red-50 text-red-700',
  medium: 'border-amber-400 bg-amber-50 text-amber-700',
  low:    'border-blue-400 bg-blue-50 text-blue-700',
};

const TYPE_ICONS = {
  index:      <TrendingUp className="w-3.5 h-3.5" />,
  rewrite:    <Zap className="w-3.5 h-3.5" />,
  structure:  <AlertTriangle className="w-3.5 h-3.5" />,
  redundancy: <X className="w-3.5 h-3.5" />,
};

export function OptimizePanel() {
  const { optimizations, setOptimizations } = useQueryStore();
  if (!optimizations) return null;

  return (
    <div className="card p-4 fade-in">
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          <Zap className="w-4 h-4 text-amber-500" />
          <span className="text-xs font-semibold text-amber-600 uppercase tracking-wide">
            Optimisation suggestions
          </span>
        </div>
        <button onClick={() => setOptimizations(null)} className="btn-icon p-1 text-slate-400">
          <X className="w-3.5 h-3.5" />
        </button>
      </div>

      {optimizations.length === 0 ? (
        <p className="text-sm text-slate-500 flex items-center gap-2">
          <span className="text-green-500">✓</span>
          This query looks well-optimised already.
        </p>
      ) : (
        <div className="space-y-2">
          {optimizations.map((s, i) => (
            <div
              key={i}
              className={`rounded-lg p-3 border-l-4 text-sm ${SEVERITY_COLORS[s.severity] || SEVERITY_COLORS.low}`}
            >
              <div className="flex items-center gap-1.5 font-medium mb-1">
                {TYPE_ICONS[s.type]}
                {s.issue}
              </div>
              <p className="text-xs opacity-80">{s.suggestion}</p>
              {s.example && (
                <code className="block mt-1.5 text-xs font-mono bg-black/10 px-2 py-1 rounded">
                  {s.example}
                </code>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

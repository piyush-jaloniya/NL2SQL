import { AlertTriangle, Clock, X, Zap } from 'lucide-react';

export function RateLimitBanner({ countdown, onDismiss }) {
  if (!countdown) return null;

  const minutes = Math.floor(countdown / 60);
  const seconds = countdown % 60;
  const timeStr = minutes > 0
    ? `${minutes}m ${String(seconds).padStart(2, '0')}s`
    : `${seconds}s`;

  return (
    <div className="flex items-center gap-3 px-4 py-3 bg-amber-50 border border-amber-200 rounded-xl text-sm fade-in">
      <AlertTriangle className="w-4 h-4 text-amber-500 flex-shrink-0" />
      <div className="flex-1">
        <span className="font-medium text-amber-800">Rate limit reached</span>
        <span className="text-amber-600 ml-2">
          You can query again in <span className="font-mono font-bold">{timeStr}</span>
        </span>
      </div>
      <button onClick={onDismiss} className="btn-icon p-1 text-amber-500 hover:text-amber-700">
        <X className="w-3.5 h-3.5" />
      </button>
    </div>
  );
}

export function RateUsageMeter({ queriesUsed, remaining, max }) {
  const pct = Math.min(100, (queriesUsed / max) * 100);
  const color = pct >= 90 ? 'bg-red-500' : pct >= 70 ? 'bg-amber-500' : 'bg-green-500';

  return (
    <div className="flex items-center gap-2" title={`${remaining} queries remaining this minute`}>
      <Zap className="w-3.5 h-3.5 text-slate-400" />
      <div className="w-20 h-1.5 bg-slate-200 rounded-full overflow-hidden">
        <div
          className={`h-full rounded-full transition-all duration-500 ${color}`}
          style={{ width: `${pct}%` }}
        />
      </div>
      <span className="text-xs text-slate-400">{remaining}/{max}</span>
    </div>
  );
}

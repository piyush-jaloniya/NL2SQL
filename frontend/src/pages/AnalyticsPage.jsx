import { useQuery as useRQ } from '@tanstack/react-query';
import { useMemo } from 'react';
import { Line, Bar } from 'react-chartjs-2';
import {
  Chart as ChartJS, CategoryScale, LinearScale, PointElement,
  LineElement, BarElement, Tooltip, Legend, Filler,
} from 'chart.js';
import { BarChart2, Clock, CheckCircle, XCircle, Zap, Database, TrendingUp, AlertCircle } from 'lucide-react';
import { analyticsApi, historyApi } from '../services/api';

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, BarElement, Tooltip, Legend, Filler);

const BASE_OPTS = {
  responsive: true, maintainAspectRatio: false,
  plugins: { legend: { display: false }, tooltip: { bodyFont: { size: 12 } } },
  scales: {
    x: { ticks: { font: { size: 11 }, maxTicksLimit: 8 }, grid: { display: false } },
    y: { ticks: { font: { size: 11 }, stepSize: 1 }, grid: { color: '#f1f5f9' }, beginAtZero: true },
  },
};

function StatCard({ label, value, icon: Icon, color, sub }) {
  const C = { blue: ['bg-blue-50','text-blue-600','text-blue-700'], green: ['bg-green-50','text-green-600','text-green-700'], red: ['bg-red-50','text-red-600','text-red-700'], amber: ['bg-amber-50','text-amber-600','text-amber-700'] }[color];
  return (
    <div className="card p-5">
      <div className="flex items-center gap-3 mb-3">
        <div className={`p-2 rounded-lg ${C[0]}`}><Icon className={`w-4 h-4 ${C[1]}`} /></div>
        <span className="text-[11px] font-bold text-slate-400 uppercase tracking-widest">{label}</span>
      </div>
      <p className={`text-3xl font-bold ${C[2]}`}>{value ?? '—'}</p>
      {sub && <p className="text-xs text-slate-400 mt-1">{sub}</p>}
    </div>
  );
}

function buildDaily(history) {
  const counts = {}, errs = {};
  history.forEach(h => {
    const d = h.created_at.slice(0, 10);
    counts[d] = (counts[d] || 0) + 1;
    if (h.status === 'error') errs[d] = (errs[d] || 0) + 1;
  });
  
  // Fill last 14 days including today
  const days = [];
  for (let i = 13; i >= 0; i--) {
    const d = new Date();
    d.setDate(d.getDate() - i);
    days.push(d.toISOString().slice(0, 10));
  }

  return {
    labels: days.map(d => new Date(d).toLocaleDateString('en', { month: 'short', day: 'numeric' })),
    queries: days.map(d => counts[d] || 0),
    errors:  days.map(d => errs[d]   || 0),
  };
}

function buildDuration(history) {
  const B = { '<500ms': 0, '500ms–1s': 0, '1–3s': 0, '>3s': 0 };
  history.filter(h => h.status === 'success' && h.duration_ms).forEach(h => {
    const ms = h.duration_ms;
    if (ms < 500) B['<500ms']++; else if (ms < 1000) B['500ms–1s']++; else if (ms < 3000) B['1–3s']++; else B['>3s']++;
  });
  return B;
}

export default function AnalyticsPage() {
  const { data: stats, isLoading: sL } = useRQ({ queryKey: ['analytics-stats'], queryFn: () => analyticsApi.stats().then(r => r.data), staleTime: 60000 });
  const { data: hist = [] }             = useRQ({ queryKey: ['history-all'], queryFn: () => historyApi.list({ limit: 200 }).then(r => r.data), staleTime: 60000 });

  const { labels, queries, errors } = useMemo(() => buildDaily(hist), [hist]);
  const durBuckets = useMemo(() => buildDuration(hist), [hist]);

  const trendData = {
    labels,
    datasets: [
      { label: 'Queries', data: queries, borderColor: '#3b82f6', backgroundColor: 'rgba(59,130,246,0.08)', fill: true, tension: 0.4, pointRadius: 3 },
      { label: 'Errors',  data: errors,  borderColor: '#ef4444', backgroundColor: 'rgba(239,68,68,0.08)',  fill: true, tension: 0.4, pointRadius: 3 },
    ],
  };
  const durData = {
    labels: Object.keys(durBuckets),
    datasets: [{ data: Object.values(durBuckets), backgroundColor: ['#10b981','#3b82f6','#f59e0b','#ef4444'], borderRadius: 6, borderSkipped: false }],
  };

  return (
    <div className="min-h-screen bg-slate-50 py-6">
      <div className="max-w-6xl mx-auto px-4 space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-bold text-slate-900 flex items-center gap-2"><BarChart2 className="w-5 h-5 text-blue-500" />Analytics</h1>
        {hist.length > 0 && <span className="text-xs text-slate-400">{hist.length} queries tracked</span>}
      </div>

      {sL ? (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">{[...Array(4)].map((_, i) => <div key={i} className="skeleton h-28 rounded-xl" />)}</div>
      ) : (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <StatCard label="Total queries"  value={stats?.total_queries?.toLocaleString()} icon={Database}     color="blue"  />
          <StatCard label="Success rate"   value={stats?.success_rate != null ? `${stats.success_rate}%` : '—'} icon={CheckCircle} color="green" sub={`${stats?.successful_queries || 0} successful`} />
          <StatCard label="Failed queries" value={stats?.failed_queries} icon={XCircle} color="red" />
          <StatCard label="Avg duration"   value={stats?.avg_duration_ms != null ? `${stats.avg_duration_ms}ms` : '—'} icon={Clock} color="amber" />
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="card p-5">
          <div className="flex items-center gap-2 mb-4"><TrendingUp className="w-4 h-4 text-blue-500" /><h2 className="text-sm font-semibold text-slate-900">Query volume — last 14 days</h2></div>
          {hist.length === 0 ? <div className="h-44 flex items-center justify-center text-slate-400 text-sm">No data yet</div> : (
            <div className="h-44"><Line data={trendData} options={{ ...BASE_OPTS, plugins: { ...BASE_OPTS.plugins, legend: { display: true, position: 'top', labels: { boxWidth: 10, font: { size: 11 } } } } }} /></div>
          )}
        </div>
        <div className="card p-5">
          <div className="flex items-center gap-2 mb-4"><Clock className="w-4 h-4 text-amber-500" /><h2 className="text-sm font-semibold text-slate-900">Response time distribution</h2></div>
          {hist.length === 0 ? <div className="h-44 flex items-center justify-center text-slate-400 text-sm">No data yet</div> : (
            <div className="h-44"><Bar data={durData} options={BASE_OPTS} /></div>
          )}
        </div>
      </div>

      {stats?.cache && (
        <div className="card p-4 flex items-center gap-3">
          <div className={`w-2 h-2 rounded-full ${stats.cache.redis === 'ok' ? 'bg-green-500' : 'bg-red-400'}`} />
          <Zap className="w-4 h-4 text-slate-400" />
          <span className="text-sm text-slate-700">Redis: <span className={`font-medium ${stats.cache.redis === 'ok' ? 'text-green-600' : 'text-red-600'}`}>{stats.cache.redis}</span>{stats.cache.used_memory_human && <span className="text-slate-400 ml-2">· {stats.cache.used_memory_human} used</span>}</span>
          <span className="ml-auto text-xs text-slate-400">{stats.saved_queries} saved {stats.saved_queries === 1 ? 'query' : 'queries'}</span>
        </div>
      )}


      </div>
    </div>
  );
}

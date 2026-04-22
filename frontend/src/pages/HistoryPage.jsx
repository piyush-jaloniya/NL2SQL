import { useState } from 'react';
import { Clock, CheckCircle, XCircle, Bookmark, Search, Database, RotateCcw } from 'lucide-react';
import { formatDistanceToNow } from 'date-fns';
import { useHistory, useSavedQueries, useSaveQuery } from '../hooks/useHistory';
import useQuery from '../hooks/useQuery';
import { useNavigate, useSearchParams } from 'react-router-dom';

const STATUS_CONFIG = {
  success: { Icon: CheckCircle, color: 'text-green-500', label: 'Success' },
  error:   { Icon: XCircle,    color: 'text-red-400',   label: 'Error'   },
};

function SaveModal({ item, onSave, onClose }) {
  const [name, setName] = useState(item.saved_name || item.natural_query.slice(0, 60));
  const { mutate, isPending } = useSaveQuery();

  return (
    <div className="fixed inset-0 bg-black/30 z-50 flex items-center justify-center p-4" onClick={onClose}>
      <div className="bg-white rounded-2xl shadow-xl p-6 w-full max-w-md" onClick={e => e.stopPropagation()}>
        <h3 className="font-semibold text-slate-900 mb-4">Save query</h3>
        <input
          className="input mb-4"
          value={name}
          onChange={e => setName(e.target.value)}
          placeholder="Give this query a name…"
          autoFocus
        />
        <div className="flex gap-2">
          <button
            onClick={() => mutate({ id: item.id, name }, { onSuccess: onClose })}
            disabled={!name.trim() || isPending}
            className="btn btn-primary flex-1"
          >
            {isPending ? 'Saving…' : 'Save'}
          </button>
          <button onClick={onClose} className="btn btn-ghost">Cancel</button>
        </div>
      </div>
    </div>
  );
}

export default function HistoryPage() {
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [saveTarget, setSaveTarget] = useState(null);
  const { replayQuery } = useQuery();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const tab = searchParams.get('tab') || 'recent';

  const { data: recentHistory = [], isLoading: recentLoading } = useHistory({ limit: 100 });
  const { data: savedHistory = [], isLoading: savedLoading } = useSavedQueries();

  const history = tab === 'saved' ? savedHistory : recentHistory;
  const isLoading = tab === 'saved' ? savedLoading : recentLoading;

  const filtered = history.filter(item => {
    if (statusFilter && item.status !== statusFilter) return false;
    if (search && !item.natural_query.toLowerCase().includes(search.toLowerCase()) &&
        !(item.generated_sql || '').toLowerCase().includes(search.toLowerCase())) return false;
    return true;
  });

  return (
    <div className="max-w-4xl mx-auto px-4 py-6">
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-6">
          <h1 className="text-xl font-bold text-slate-900">Query history</h1>
          <div className="flex bg-slate-100 p-1 rounded-lg">
            <button
              onClick={() => setSearchParams({ tab: 'recent' })}
              className={`px-3 py-1.5 text-sm font-medium rounded-md transition-colors ${tab === 'recent' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500 hover:text-slate-700'}`}
            >
              Recent
            </button>
            <button
              onClick={() => setSearchParams({ tab: 'saved' })}
              className={`px-3 py-1.5 text-sm font-medium rounded-md transition-colors ${tab === 'saved' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500 hover:text-slate-700'}`}
            >
              Saved Queries
            </button>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <div className="relative">
            <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
            <input
              type="text"
              placeholder="Search queries…"
              value={search}
              onChange={e => setSearch(e.target.value)}
              className="input pl-8 py-1.5 text-sm w-56"
            />
          </div>
          <select
            value={statusFilter}
            onChange={e => setStatusFilter(e.target.value)}
            className="input py-1.5 text-sm w-32"
          >
            <option value="">All status</option>
            <option value="success">Success</option>
            <option value="error">Error</option>
          </select>
        </div>
      </div>

      {isLoading ? (
        <div className="space-y-3">
          {[...Array(8)].map((_, i) => <div key={i} className="skeleton h-20 w-full rounded-xl" />)}
        </div>
      ) : filtered.length === 0 ? (
        <div className="card p-12 text-center text-slate-400">
          <Clock className="w-10 h-10 mx-auto mb-3 opacity-30" />
          <p>{search || statusFilter ? 'No queries match your filters' : 'No query history yet'}</p>
        </div>
      ) : (
        <div className="space-y-2">
          {filtered.map(item => {
            const { Icon, color, label } = STATUS_CONFIG[item.status] || STATUS_CONFIG.success;
            return (
              <div key={item.id} className="card p-4 hover:shadow-md transition-shadow">
                <div className="flex items-start gap-3">
                  <Icon className={`w-4 h-4 ${color} mt-0.5 flex-shrink-0`} />
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-medium text-slate-800 leading-snug">
                      {item.natural_query}
                    </p>
                    {item.generated_sql && (
                      <p className="text-xs font-mono text-slate-400 mt-1 truncate">
                        {item.generated_sql.slice(0, 120)}
                      </p>
                    )}
                    <div className="flex items-center gap-3 mt-2 text-xs text-slate-400">
                      {item.row_count != null && <span><Database className="w-3 h-3 inline mr-0.5" />{item.row_count.toLocaleString()} rows</span>}
                      {item.duration_ms != null && <span><Clock className="w-3 h-3 inline mr-0.5" />{item.duration_ms}ms</span>}
                      <span>{formatDistanceToNow(new Date(item.created_at), { addSuffix: true })}</span>
                      {item.saved_name && <span className="badge badge-blue">{item.saved_name}</span>}
                    </div>
                  </div>
                  <div className="flex gap-1 flex-shrink-0">
                    <button
                      onClick={() => { replayQuery(item.natural_query, item.generated_sql); navigate('/'); }}
                      className="btn-icon p-1.5" title="Replay query"
                    >
                      <RotateCcw className="w-3.5 h-3.5" />
                    </button>
                    <button
                      onClick={() => setSaveTarget(item)}
                      className="btn-icon p-1.5" title="Save query"
                    >
                      <Bookmark className={`w-3.5 h-3.5 ${item.saved_name ? 'text-blue-500 fill-blue-500' : ''}`} />
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {saveTarget && <SaveModal item={saveTarget} onClose={() => setSaveTarget(null)} />}
    </div>
  );
}

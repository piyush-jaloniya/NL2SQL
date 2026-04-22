/**
 * HistorySidebar — Recent and saved queries with one-click replay.
 *
 * H9 FIX: replayQuery navigates to "/" after loading SQL into the editor.
 *         Previously replay from the sidebar was silent when the user was
 *         on /history — the editor updated but nothing visible happened.
 */
import { useState } from 'react';
import { History, Bookmark, CheckCircle, XCircle, BookmarkX } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { formatDistanceToNow } from 'date-fns';
import { useHistory, useSavedQueries } from '../../hooks/useHistory';
import { historyApi } from '../../services/api';
import { useQueryClient } from '@tanstack/react-query';
import useQuery from '../../hooks/useQuery';
import SaveQueryModal from '../query/SaveQueryModal';
import toast from 'react-hot-toast';

const STATUS_ICON = {
  success: <CheckCircle className="w-3 h-3 text-green-500 flex-shrink-0" />,
  error:   <XCircle    className="w-3 h-3 text-red-400   flex-shrink-0" />,
};

function HistoryItem({ item, onSave, onUnsave, onReplay }) {
  const [hovered, setHovered] = useState(false);
  return (
    <div
      className="group relative px-2 py-0.5"
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
    >
      <button
        onClick={() => onReplay(item.natural_query, item.generated_sql)}
        className="w-full text-left px-2 py-2 hover:bg-slate-100 rounded-lg transition-colors flex items-start gap-2"
      >
        <span className="mt-0.5">{STATUS_ICON[item.status] || STATUS_ICON.success}</span>
        <div className="min-w-0 flex-1 pr-5">
          <p className="text-xs text-slate-700 font-medium truncate group-hover:text-blue-600 transition-colors">
            {item.saved_name
              ? <><Bookmark className="w-3 h-3 inline mr-1 text-blue-400" fill="currentColor" />{item.saved_name}</>
              : item.natural_query}
          </p>
          <p className="text-[10px] text-slate-400 mt-0.5">
            {item.row_count != null ? `${item.row_count.toLocaleString()} rows · ` : ''}
            {formatDistanceToNow(new Date(item.created_at), { addSuffix: true })}
          </p>
        </div>
      </button>
      {hovered && (
        <button
          onClick={e => { e.stopPropagation(); item.saved_name ? onUnsave(item) : onSave(item); }}
          className={`absolute right-3 top-1/2 -translate-y-1/2 btn-icon p-1 ${
            item.saved_name
              ? 'text-blue-400 hover:text-red-400'
              : 'text-slate-300 hover:text-blue-500'
          }`}
          title={item.saved_name ? 'Remove bookmark' : 'Save query'}
        >
          {item.saved_name
            ? <BookmarkX className="w-3.5 h-3.5" />
            : <Bookmark  className="w-3.5 h-3.5" />}
        </button>
      )}
    </div>
  );
}

export default function HistorySidebar() {
  const [tab, setTab]             = useState('recent');
  const [saveTarget, setSaveTarget] = useState(null);
  const { data: history = [], isLoading: histLoading } = useHistory({ limit: 30 });
  const { data: saved = [],   isLoading: savedLoading } = useSavedQueries();
  const { replayQuery } = useQuery();
  const navigate = useNavigate();   // H9 FIX
  const qc = useQueryClient();

  const handleUnsave = async (item) => {
    try {
      await historyApi.unsave(item.id);
      qc.invalidateQueries({ queryKey: ['saved-queries'] });
      qc.invalidateQueries({ queryKey: ['history'] });
      toast.success('Bookmark removed');
    } catch { toast.error('Failed to remove bookmark'); }
  };

  // H9 FIX: Navigate to Dashboard after loading the query so the user can
  // see the populated editor regardless of which page they're currently on.
  const handleReplay = (naturalQuery, sql) => {
    replayQuery(naturalQuery, sql);
    navigate('/');
  };

  const items   = tab === 'recent' ? history : saved;
  const loading = tab === 'recent' ? histLoading : savedLoading;

  return (
    <div className="flex flex-col h-full">
      {/* Tabs */}
      <div className="flex border-b border-slate-100 px-2 pt-1 flex-shrink-0">
        {[
          { id: 'recent', Icon: History,  label: 'Recent' },
          { id: 'saved',  Icon: Bookmark, label: 'Saved'  },
        ].map(({ id, Icon, label }) => (
          <button
            key={id}
            onClick={() => setTab(id)}
            className={`flex items-center gap-1.5 px-3 py-2 text-xs font-medium border-b-2 transition-colors ${
              tab === id
                ? 'border-blue-500 text-blue-600'
                : 'border-transparent text-slate-500 hover:text-slate-700'
            }`}
          >
            <Icon className="w-3.5 h-3.5" />
            {label}
            {tab === id && items.length > 0 && (
              <span className="ml-0.5 px-1.5 bg-blue-100 text-blue-600 rounded-full text-[10px]">
                {items.length}
              </span>
            )}
          </button>
        ))}
      </div>

      {/* List */}
      <div className="flex-1 overflow-y-auto py-1">
        {loading ? (
          <div className="space-y-1.5 p-3">
            {[...Array(5)].map((_, i) => <div key={i} className="skeleton h-10 w-full rounded-lg" />)}
          </div>
        ) : items.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-10 text-slate-400 text-xs gap-2">
            {tab === 'recent'
              ? <History  className="w-6 h-6 opacity-40" />
              : <Bookmark className="w-6 h-6 opacity-40" />}
            <p className="text-center px-4 leading-relaxed whitespace-pre-line">
              {tab === 'recent'
                ? 'No queries yet.\nAsk your first question above.'
                : 'No saved queries.\nBookmark one from history.'}
            </p>
          </div>
        ) : (
          items.map(item => (
            <HistoryItem
              key={item.id}
              item={item}
              onReplay={handleReplay}
              onSave={setSaveTarget}
              onUnsave={handleUnsave}
            />
          ))
        )}
      </div>

      {saveTarget && (
        <SaveQueryModal item={saveTarget} onClose={() => setSaveTarget(null)} />
      )}
    </div>
  );
}

import React, { useState } from 'react';
import { useQuery as useRQ } from '@tanstack/react-query';
import { AlertCircle, CheckCircle, Trash2, X } from 'lucide-react';
import { analyticsApi, historyApi } from '../services/api';
import { useClearHistory } from '../hooks/useHistory';
import QueryAuditLog from '../components/analytics/QueryAuditLog';

export default function LogsPage() {
  const { data: errs,  isLoading: eL } = useRQ({ queryKey: ['analytics-errors'], queryFn: () => analyticsApi.errors().then(r => r.data), staleTime: 60000 });
  const { data: hist = [] }             = useRQ({ queryKey: ['history-all'], queryFn: () => historyApi.list({ limit: 200 }).then(r => r.data), staleTime: 60000 });
  const { mutate: clearLogs, isPending } = useClearHistory();
  const [clearType, setClearType] = useState(null); // 'error' or 'all'

  const handleConfirm = () => {
    clearLogs(clearType);
    setClearType(null);
  };

  return (
    <>
      <div className="min-h-screen bg-slate-50 py-6 relative">
        <div className="max-w-6xl mx-auto px-4 space-y-6">
          <h1 className="text-xl font-bold text-slate-900">Audit Logs</h1>

        <div>
          <h2 className="text-base font-semibold text-slate-900 mb-3 flex items-center justify-between">
            <span className="flex items-center gap-2">
              <AlertCircle className="w-4 h-4 text-red-500" />Error log{errs?.count > 0 && <span className="badge badge-red ml-1">{errs.count}</span>}
            </span>
            {errs?.count > 0 && (
              <button onClick={() => setClearType('error')} className="btn btn-outline btn-sm text-red-600 hover:bg-red-50 border-slate-200 bg-white py-1">
                <Trash2 className="w-3.5 h-3.5 mr-1" /> Clear Errors
              </button>
            )}
          </h2>
          {eL ? (
            <div className="space-y-2">{[...Array(3)].map((_, i) => <div key={i} className="skeleton h-16 rounded-xl" />)}</div>
          ) : !errs?.errors?.length ? (
            <div className="card p-10 text-center"><CheckCircle className="w-9 h-9 mx-auto mb-2 text-green-400" /><p className="text-sm text-slate-500">No errors recorded — great job!</p></div>
          ) : (
            <div className="space-y-2">
              {errs.errors.map(err => (
                <div key={err.id} className="card p-4 border-l-4 border-red-300">
                  <div className="flex items-start justify-between gap-4">
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-medium text-slate-800 mb-1 truncate">{err.natural_query}</p>
                      {err.generated_sql && <p className="text-xs font-mono text-slate-400 truncate mb-1">{err.generated_sql.slice(0, 100)}</p>}
                      {err.error_message && <p className="text-xs text-red-600 font-mono">{err.error_message}</p>}
                    </div>
                    <span className="text-xs text-slate-400 flex-shrink-0">{new Date(err.created_at).toLocaleString()}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <QueryAuditLog history={hist} onClearClick={() => setClearType('all')} />
        </div>
      </div>

      {/* Custom Confirm Modal */}
      {clearType && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/40 backdrop-blur-sm animate-in fade-in duration-200">
          <div className="bg-white rounded-xl shadow-xl w-full max-w-md overflow-hidden animate-in zoom-in-95 duration-200">
            <div className="p-5 border-b border-slate-100 flex justify-between items-center bg-slate-50">
              <h3 className="font-semibold text-slate-900 flex items-center gap-2">
                <Trash2 className="w-5 h-5 text-red-500" />
                Clear {clearType === 'error' ? 'Error Logs' : 'Audit Logs'}
              </h3>
              <button onClick={() => setClearType(null)} className="text-slate-400 hover:text-slate-600 transition-colors">
                <X className="w-5 h-5" />
              </button>
            </div>
            <div className="p-6 text-slate-600 text-sm">
              <p>Are you sure you want to permanently delete {clearType === 'error' ? 'all error logs' : 'all query audit logs'}?</p>
              <p className="mt-2 text-red-600 font-medium">This action cannot be undone.</p>
            </div>
            <div className="p-4 bg-slate-50 border-t border-slate-100 flex justify-end gap-3">
              <button onClick={() => setClearType(null)} className="btn btn-outline" disabled={isPending}>
                Cancel
              </button>
              <button onClick={handleConfirm} className="btn bg-red-600 hover:bg-red-700 text-white border-transparent" disabled={isPending}>
                {isPending ? 'Clearing...' : 'Yes, Delete'}
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}

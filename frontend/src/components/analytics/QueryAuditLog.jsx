import React, { useState } from 'react';
import { Search, Info, CheckCircle, XCircle, Code2, Clock, Trash2 } from 'lucide-react';

export default function QueryAuditLog({ history, onClearClick }) {
  const [searchTerm, setSearchTerm] = useState('');

  // Filter history based on search term
  const filteredHistory = history.filter(item => {
    const term = searchTerm.toLowerCase();
    return (
      (item.natural_query && item.natural_query.toLowerCase().includes(term)) ||
      (item.generated_sql && item.generated_sql.toLowerCase().includes(term)) ||
      (item.status && item.status.toLowerCase().includes(term))
    );
  });

  return (
    <div className="bg-white rounded-xl shadow-sm border border-slate-200 flex flex-col overflow-hidden">
      {/* Header and Search */}
      <div className="p-5 border-b border-slate-100 flex items-center justify-between gap-4">
        <h2 className="text-base font-semibold text-slate-900 flex items-center gap-2">
          <Code2 className="w-5 h-5 text-blue-500" />
          Query Audit Log
        </h2>
        <div className="flex items-center gap-3 w-full max-w-md justify-end">
          <div className="relative w-full max-w-sm">
            <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none">
              <Search className="h-4 w-4 text-slate-400" />
            </div>
            <input
              type="text"
              className="input pl-9"
              placeholder="Search queries, SQL, or status..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
            />
          </div>
          {onClearClick && history.length > 0 && (
            <button onClick={onClearClick} className="btn btn-outline btn-sm text-red-600 hover:bg-red-50 border-slate-200 whitespace-nowrap bg-white py-1.5 px-3">
              <Trash2 className="w-3.5 h-3.5 mr-1" /> Clear All
            </button>
          )}
        </div>
      </div>

      {/* Table */}
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm text-slate-600">
          <thead className="text-[11px] uppercase tracking-widest bg-slate-50 text-slate-500 font-bold border-b border-slate-200">
            <tr>
              <th className="px-5 py-3 rounded-tl-lg">Status</th>
              <th className="px-5 py-3">Natural Query</th>
              <th className="px-5 py-3 hidden md:table-cell">Generated SQL</th>
              <th className="px-5 py-3 text-right">Duration</th>
              <th className="px-5 py-3 text-right rounded-tr-lg">Time</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {filteredHistory.length === 0 ? (
              <tr>
                <td colSpan="5" className="px-5 py-10 text-center text-slate-400">
                  No queries found matching your search.
                </td>
              </tr>
            ) : (
              filteredHistory.map((row) => (
                <tr key={row.id} className="hover:bg-slate-50 transition-colors group">
                  <td className="px-5 py-4 whitespace-nowrap">
                    {row.status === 'success' ? (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-700 text-xs font-medium">
                        <CheckCircle className="w-3 h-3" /> Success
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-rose-100 text-rose-700 text-xs font-medium" title={row.error_message}>
                        <XCircle className="w-3 h-3" /> Error
                      </span>
                    )}
                  </td>
                  <td className="px-5 py-4 max-w-xs truncate font-medium text-slate-800" title={row.natural_query}>
                    {row.natural_query || <span className="text-slate-400 italic">No query text</span>}
                  </td>
                  <td className="px-5 py-4 hidden md:table-cell max-w-md">
                    {row.generated_sql ? (
                      <div className="font-mono text-xs text-slate-500 truncate" title={row.generated_sql}>
                        {row.generated_sql}
                      </div>
                    ) : (
                      <span className="text-slate-400 italic text-xs">None generated</span>
                    )}
                  </td>
                  <td className="px-5 py-4 whitespace-nowrap text-right">
                    {row.duration_ms ? (
                      <span className="flex items-center justify-end gap-1 text-xs">
                        <Clock className="w-3 h-3 text-slate-400" />
                        {row.duration_ms}ms
                      </span>
                    ) : (
                      <span className="text-slate-300">—</span>
                    )}
                  </td>
                  <td className="px-5 py-4 whitespace-nowrap text-right text-xs text-slate-400">
                    {new Date(row.created_at).toLocaleString(undefined, {
                      month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit'
                    })}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

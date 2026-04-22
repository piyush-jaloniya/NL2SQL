import { useState, useMemo } from 'react';
import { ChevronUp, ChevronDown, ChevronsUpDown, Download, AlertTriangle } from 'lucide-react';
import toast from 'react-hot-toast';

const PAGE_SIZE = 50;

function exportCSV(columns, rows) {
  const header = columns.join(',');
  const body = rows.map(r =>
    r.map(v => (v === null ? '' : typeof v === 'string' && v.includes(',') ? `"${v}"` : v)).join(',')
  ).join('\n');
  const blob = new Blob([`${header}\n${body}`], { type: 'text/csv' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = `results-${Date.now()}.csv`;
  link.click();
  URL.revokeObjectURL(url);
  toast.success(`Exported ${rows.length} rows as CSV`);
}

export default function TableView({ columns, rows, truncated }) {
  const [sortCol, setSortCol] = useState(null);
  const [sortDir, setSortDir] = useState('asc');
  const [page, setPage] = useState(0);

  const sorted = useMemo(() => {
    if (sortCol === null) return rows;
    const ci = sortCol;
    return [...rows].sort((a, b) => {
      const av = a[ci], bv = b[ci];
      if (av === null) return 1;
      if (bv === null) return -1;
      const cmp = typeof av === 'number' ? av - bv : String(av).localeCompare(String(bv));
      return sortDir === 'asc' ? cmp : -cmp;
    });
  }, [rows, sortCol, sortDir]);

  const pageData = sorted.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE);
  const totalPages = Math.ceil(sorted.length / PAGE_SIZE);

  const handleSort = (ci) => {
    if (sortCol === ci) setSortDir(d => d === 'asc' ? 'desc' : 'asc');
    else { setSortCol(ci); setSortDir('asc'); }
    setPage(0);
  };

  const SortIcon = ({ ci }) => {
    if (sortCol !== ci) return <ChevronsUpDown className="w-3 h-3 text-slate-400" />;
    return sortDir === 'asc' ? <ChevronUp className="w-3 h-3 text-blue-500" /> : <ChevronDown className="w-3 h-3 text-blue-500" />;
  };

  return (
    <div className="space-y-3">
      {/* Toolbar */}
      <div className="flex items-center justify-between">
        <span className="text-xs text-slate-500">
          {rows.length.toLocaleString()} row{rows.length !== 1 ? 's' : ''}
          {truncated && ' (truncated at 1,000)'}
        </span>
        <button
          onClick={() => exportCSV(columns, rows)}
          className="btn btn-outline btn-sm gap-1.5"
        >
          <Download className="w-3.5 h-3.5" />
          CSV
        </button>
      </div>

      {/* Truncation warning */}
      {truncated && (
        <div className="flex items-center gap-2 text-xs text-amber-600 bg-amber-50 px-3 py-2 rounded-lg">
          <AlertTriangle className="w-3.5 h-3.5 flex-shrink-0" />
          Results limited to 1,000 rows. Add a LIMIT clause or filter to see specific data.
        </div>
      )}

      {/* Table */}
      <div className="overflow-auto rounded-lg border border-slate-200">
        <table className="w-full text-xs">
          <thead className="bg-slate-50 border-b border-slate-200 text-[11px] font-bold text-slate-500 uppercase tracking-widest">
            <tr>
              {columns.map((col, ci) => (
                <th
                  key={ci}
                  onClick={() => handleSort(ci)}
                  className="px-3 py-2.5 text-left cursor-pointer hover:bg-slate-100 select-none whitespace-nowrap"
                >
                  <span className="flex items-center gap-1">
                    {col}
                    <SortIcon ci={ci} />
                  </span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {pageData.map((row, ri) => (
              <tr
                key={ri}
                className={`border-b border-slate-100 hover:bg-slate-50 transition-colors ${ri % 2 === 0 ? 'bg-white' : 'bg-slate-50/30'}`}
              >
                {row.map((cell, ci) => (
                  <td key={ci} className="px-3 py-2 text-slate-700 max-w-xs truncate" title={String(cell ?? '')}>
                    {cell === null ? (
                      <span className="text-slate-400 italic">null</span>
                    ) : typeof cell === 'number' ? (
                      <span className="font-mono text-blue-700">{cell.toLocaleString()}</span>
                    ) : (
                      String(cell)
                    )}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex items-center justify-between text-xs text-slate-500">
          <span>Page {page + 1} of {totalPages}</span>
          <div className="flex gap-1">
            <button
              onClick={() => setPage(p => Math.max(0, p - 1))}
              disabled={page === 0}
              className="btn btn-outline btn-sm"
            >
              ← Prev
            </button>
            <button
              onClick={() => setPage(p => Math.min(totalPages - 1, p + 1))}
              disabled={page >= totalPages - 1}
              className="btn btn-outline btn-sm"
            >
              Next →
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

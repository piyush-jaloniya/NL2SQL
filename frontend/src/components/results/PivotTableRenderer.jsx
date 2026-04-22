import React, { useState, useMemo } from 'react';
import { Settings2 } from 'lucide-react';

const AGG_TYPES = ['Sum', 'Average', 'Count', 'Min', 'Max'];

export default function PivotTableRenderer({ columns, rows }) {
  const [rowDim, setRowDim] = useState(columns[0] || '');
  const [colDim, setColDim] = useState(columns.length > 1 ? columns[1] : '');
  const [metric, setMetric] = useState(columns.length > 2 ? columns[2] : (columns[1] || columns[0]));
  const [aggType, setAggType] = useState('Sum');

  const { pivotData, rowHeaders, colHeaders, grandTotal } = useMemo(() => {
    if (!rowDim || !metric) return { pivotData: {}, rowHeaders: [], colHeaders: [], grandTotal: 0 };

    const rIdx = columns.indexOf(rowDim);
    const cIdx = columns.indexOf(colDim);
    const mIdx = columns.indexOf(metric);

    const data = {};
    const rSet = new Set();
    const cSet = new Set();
    let totalVals = [];

    rows.forEach(r => {
      const rVal = String(r[rIdx] ?? '(Blank)');
      const cVal = cIdx >= 0 ? String(r[cIdx] ?? '(Blank)') : 'Total';
      const mVal = Number(r[mIdx]) || 0;

      rSet.add(rVal);
      cSet.add(cVal);

      if (!data[rVal]) data[rVal] = {};
      if (!data[rVal][cVal]) data[rVal][cVal] = [];
      data[rVal][cVal].push(mVal);
      totalVals.push(mVal);
    });

    const aggregate = (vals) => {
      if (!vals || vals.length === 0) return null;
      if (aggType === 'Count') return vals.length;
      if (aggType === 'Sum') return vals.reduce((a, b) => a + b, 0);
      if (aggType === 'Average') return vals.reduce((a, b) => a + b, 0) / vals.length;
      if (aggType === 'Min') return Math.min(...vals);
      if (aggType === 'Max') return Math.max(...vals);
      return 0;
    };

    const pivotData = {};
    Object.keys(data).forEach(r => {
      pivotData[r] = {};
      Object.keys(data[r]).forEach(c => {
        pivotData[r][c] = aggregate(data[r][c]);
      });
    });

    return {
      pivotData,
      rowHeaders: Array.from(rSet).sort(),
      colHeaders: Array.from(cSet).sort(),
      grandTotal: aggregate(totalVals)
    };
  }, [columns, rows, rowDim, colDim, metric, aggType]);

  const formatVal = (val) => {
    if (val === null || val === undefined) return '—';
    if (Number.isInteger(val)) return val.toLocaleString();
    return val.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  };

  return (
    <div className="flex flex-col h-full border border-slate-200 rounded-lg overflow-hidden bg-white">
      {/* Pivot Controls */}
      <div className="flex flex-wrap items-center gap-4 bg-slate-50 border-b border-slate-200 p-3">
        <div className="flex items-center gap-2 text-slate-500">
          <Settings2 className="w-4 h-4" />
          <span className="text-[11px] font-bold uppercase tracking-widest">Pivot Setup</span>
        </div>
        <div className="w-px h-5 bg-slate-300"></div>
        
        <div className="flex items-center gap-2">
          <label className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">Rows</label>
          <select className="input input-sm h-7 py-0 text-xs w-28 bg-white" value={rowDim} onChange={e => setRowDim(e.target.value)}>
            {columns.map(c => <option key={c} value={c}>{c}</option>)}
          </select>
        </div>

        <div className="flex items-center gap-2">
          <label className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">Columns</label>
          <select className="input input-sm h-7 py-0 text-xs w-28 bg-white" value={colDim} onChange={e => setColDim(e.target.value)}>
            <option value="">(None)</option>
            {columns.map(c => <option key={c} value={c}>{c}</option>)}
          </select>
        </div>

        <div className="flex items-center gap-2">
          <label className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">Values</label>
          <select className="input input-sm h-7 py-0 text-xs w-28 bg-white" value={metric} onChange={e => setMetric(e.target.value)}>
            {columns.map(c => <option key={c} value={c}>{c}</option>)}
          </select>
        </div>

        <div className="flex items-center gap-2">
          <label className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">Agg</label>
          <select className="input input-sm h-7 py-0 text-xs w-24 bg-white" value={aggType} onChange={e => setAggType(e.target.value)}>
            {AGG_TYPES.map(a => <option key={a} value={a}>{a}</option>)}
          </select>
        </div>
      </div>

      {/* Pivot Table View */}
      <div className="flex-1 overflow-auto bg-white p-4">
        {rowHeaders.length === 0 ? (
          <div className="text-center text-slate-400 py-10 text-sm">Select metrics to build pivot</div>
        ) : (
          <table className="w-full text-sm text-left border-collapse border border-slate-200">
            <thead className="bg-slate-50 sticky top-0 z-10">
              <tr>
                <th className="px-4 py-2 font-semibold text-slate-700 border border-slate-200 shadow-[0_1px_0_#e2e8f0]">{rowDim}</th>
                {colHeaders.map(ch => (
                  <th key={ch} className="px-4 py-2 font-semibold text-slate-700 border border-slate-200 text-right shadow-[0_1px_0_#e2e8f0]">
                    {ch}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rowHeaders.map((rh, i) => (
                <tr key={rh} className={i % 2 === 0 ? 'bg-white' : 'bg-slate-50/50'}>
                  <td className="px-4 py-2 font-medium text-slate-700 border border-slate-200">{rh}</td>
                  {colHeaders.map(ch => (
                    <td key={ch} className="px-4 py-2 text-slate-600 border border-slate-200 text-right">
                      {formatVal(pivotData[rh]?.[ch])}
                    </td>
                  ))}
                </tr>
              ))}
              <tr className="bg-slate-100 font-semibold border-t-2 border-slate-300">
                <td className="px-4 py-2 text-slate-800 border border-slate-200">Grand Total</td>
                <td colSpan={colHeaders.length} className="px-4 py-2 text-slate-800 text-right border border-slate-200">
                  {formatVal(grandTotal)}
                </td>
              </tr>
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

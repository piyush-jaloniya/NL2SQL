import { useState, useMemo } from 'react';
import { 
  BarChart2, TrendingUp, PieChart, Table, Filter, 
  ChevronRight, Layout, Database, AlertCircle, RefreshCcw
} from 'lucide-react';
import { Bar, Line, Pie, Scatter } from 'react-chartjs-2';
import {
  Chart as ChartJS, CategoryScale, LinearScale, BarElement, 
  LineElement, PointElement, ArcElement, Title, Tooltip, Legend, Filler
} from 'chart.js';

ChartJS.register(
  CategoryScale, LinearScale, BarElement, LineElement,
  PointElement, ArcElement, Title, Tooltip, Legend, Filler
);

const PALETTE = [
  '#3b82f6','#10b981','#f59e0b','#ef4444','#8b5cf6',
  '#06b6d4','#f97316','#84cc16','#ec4899','#6366f1',
];

export default function VisualExplorer({ columns, column_types = [], rows }) {
  const [xAxis, setXAxis] = useState(columns[0] || '');
  const [yAxis, setYAxis] = useState(columns[1] || columns[0] || '');
  const [chartType, setChartType] = useState('bar');
  const [filters, setFilters] = useState({}); // { colIndex: [selectedValues] }

  // 1. Infer types and group fields
  const { dimensions, measures, types } = useMemo(() => {
    const dims = [];
    const meass = [];
    
    // Fallback: If column_types is missing, infer from first row
    const inferredTypes = (column_types && column_types.length > 0) ? column_types : columns.map((col, i) => {
        const val = rows[0]?.[i];
        if (typeof val === 'number') return 'numeric';
        if (col.toLowerCase().includes('date') || col.toLowerCase().includes('time')) return 'datetime';
        return 'categorical';
    });

    columns.forEach((col, i) => {
      const type = inferredTypes[i];
      if (type === 'numeric') meass.push({ name: col, index: i });
      else dims.push({ name: col, index: i });
    });
    return { dimensions: dims, measures: meass, types: inferredTypes };
  }, [columns, column_types, rows]);

  // 2. Identify unique values for filters
  const uniqueValues = useMemo(() => {
    const map = {};
    columns.forEach((col, i) => {
      const vals = new Set();
      rows.forEach(r => {
        if (r[i] !== null && r[i] !== undefined) vals.add(r[i]);
      });
      map[i] = Array.from(vals).sort();
    });
    return map;
  }, [columns, rows]);

  // 3. Filter data
  const filteredRows = useMemo(() => {
    return rows.filter(row => {
      return Object.entries(filters).every(([colIdx, selected]) => {
        if (selected.length === 0) return true;
        return selected.includes(row[colIdx]);
      });
    });
  }, [rows, filters]);

  // 4. Suggest chart types
  const suggestions = useMemo(() => {
    const xIdx = columns.indexOf(xAxis);
    const yIdx = columns.indexOf(yAxis);
    const xType = types[xIdx];
    const yType = types[yIdx];

    const suggested = [];

    // Table is always an option
    suggested.push({ id: 'table', icon: Table, label: 'Table' });

    if (xType === 'categorical' && yType === 'numeric') {
      suggested.push({ id: 'bar', icon: BarChart2, label: 'Bar' });
      suggested.push({ id: 'pie', icon: PieChart, label: 'Pie' });
    } else if (xType === 'datetime' && yType === 'numeric') {
      suggested.push({ id: 'line', icon: TrendingUp, label: 'Line' });
      suggested.push({ id: 'bar', icon: BarChart2, label: 'Bar' });
    } else if (xType === 'numeric' && yType === 'numeric') {
      suggested.push({ id: 'scatter', icon: Layout, label: 'Scatter' });
      suggested.push({ id: 'line', icon: TrendingUp, label: 'Line' });
    } else {
      suggested.push({ id: 'bar', icon: BarChart2, label: 'Bar' });
    }

    return suggested;
  }, [xAxis, yAxis, columns, types]);

  // Auto-set chart type if current is not in suggestions
  useMemo(() => {
    if (!suggestions.find(s => s.id === chartType)) {
      setChartType(suggestions[0]?.id || 'table');
    }
  }, [suggestions]);

  // 5. Build Chart Data
  const chartData = useMemo(() => {
    const xIdx = columns.indexOf(xAxis);
    const yIdx = columns.indexOf(yAxis);
    
    const labels = filteredRows.map(r => String(r[xIdx] ?? ''));
    const values = filteredRows.map(r => Number(r[yIdx]) || 0);

    if (chartType === 'pie') {
      return {
        labels,
        datasets: [{
          data: values,
          backgroundColor: PALETTE,
          borderWidth: 1,
        }]
      };
    }

    if (chartType === 'scatter') {
        return {
            datasets: [{
                label: `${yAxis} vs ${xAxis}`,
                data: filteredRows.map(r => ({ x: r[xIdx], y: r[yIdx] })),
                backgroundColor: PALETTE[0],
            }]
        }
    }

    return {
      labels,
      datasets: [{
        label: yAxis,
        data: values,
        backgroundColor: chartType === 'line' ? `${PALETTE[0]}22` : PALETTE[0],
        borderColor: PALETTE[0],
        borderWidth: 2,
        fill: chartType === 'line',
        tension: 0.3,
      }]
    };
  }, [filteredRows, xAxis, yAxis, chartType, columns]);

  const toggleFilter = (colIdx, val) => {
    setFilters(prev => {
      const current = prev[colIdx] || [];
      if (current.includes(val)) {
        return { ...prev, [colIdx]: current.filter(v => v !== val) };
      } else {
        return { ...prev, [colIdx]: [...current, val] };
      }
    });
  };

  const ChartComp = chartType === 'bar' ? Bar : chartType === 'line' ? Line : chartType === 'pie' ? Pie : Scatter;

  return (
    <div className="flex h-[600px] bg-white border border-slate-200 rounded-xl overflow-hidden shadow-sm">
      {/* Sidebar - Fields */}
      <div className="w-56 border-r border-slate-200 bg-slate-50 flex flex-col">
        <div className="p-3 border-b border-slate-200 bg-white">
          <h3 className="text-xs font-bold text-slate-400 uppercase tracking-wider flex items-center gap-2">
            <Database className="w-3.5 h-3.5" /> Fields
          </h3>
        </div>
        <div className="flex-1 overflow-y-auto p-2 space-y-4">
          <div>
            <h4 className="text-[10px] font-bold text-blue-600 uppercase mb-1 px-2">Dimensions</h4>
            {dimensions.map(f => (
              <button 
                key={f.name}
                onClick={() => setXAxis(f.name)}
                className={`w-full text-left px-2 py-1.5 text-xs rounded transition-colors flex items-center gap-2 ${xAxis === f.name ? 'bg-blue-100 text-blue-700 font-medium' : 'text-slate-600 hover:bg-slate-200/50'}`}
              >
                <ChevronRight className={`w-3 h-3 ${xAxis === f.name ? 'text-blue-500' : 'text-slate-300'}`} />
                {f.name}
              </button>
            ))}
          </div>
          <div>
            <h4 className="text-[10px] font-bold text-green-600 uppercase mb-1 px-2">Measures</h4>
            {measures.map(f => (
              <button 
                key={f.name}
                onClick={() => setYAxis(f.name)}
                className={`w-full text-left px-2 py-1.5 text-xs rounded transition-colors flex items-center gap-2 ${yAxis === f.name ? 'bg-green-100 text-green-700 font-medium' : 'text-slate-600 hover:bg-slate-200/50'}`}
              >
                <ChevronRight className={`w-3 h-3 ${yAxis === f.name ? 'text-green-500' : 'text-slate-300'}`} />
                {f.name}
              </button>
            ))}
          </div>
        </div>

        {/* Show Me Panel */}
        <div className="p-3 border-t border-slate-200 bg-white">
          <h3 className="text-[10px] font-bold text-slate-400 uppercase tracking-wider mb-2">Show Me</h3>
          <div className="grid grid-cols-3 gap-1">
            {suggestions.map(s => (
              <button
                key={s.id}
                onClick={() => setChartType(s.id)}
                className={`p-2 rounded border transition-all flex flex-col items-center justify-center gap-1 ${chartType === s.id ? 'bg-blue-600 border-blue-600 text-white shadow-md scale-105 z-10' : 'bg-slate-50 border-slate-200 text-slate-400 hover:border-blue-300 hover:text-blue-500'}`}
                title={s.label}
              >
                <s.icon className="w-4 h-4" />
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Main Content */}
      <div className="flex-1 flex flex-col bg-white">
        {/* Shelves */}
        <div className="p-3 border-b border-slate-100 bg-slate-50/30 flex flex-col gap-2">
          <div className="flex items-center gap-3">
            <div className="w-16 text-[10px] font-bold text-slate-400 uppercase">Columns</div>
            <div className="flex-1 flex items-center gap-2 bg-white border border-slate-200 rounded px-2 py-1 min-h-[32px]">
              <span className="bg-blue-100 text-blue-700 text-[11px] px-2 py-0.5 rounded flex items-center gap-1 font-medium border border-blue-200 shadow-sm">
                {xAxis}
              </span>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <div className="w-16 text-[10px] font-bold text-slate-400 uppercase">Rows</div>
            <div className="flex-1 flex items-center gap-2 bg-white border border-slate-200 rounded px-2 py-1 min-h-[32px]">
              <span className="bg-green-100 text-green-700 text-[11px] px-2 py-0.5 rounded flex items-center gap-1 font-medium border border-green-200 shadow-sm">
                SUM({yAxis})
              </span>
            </div>
          </div>
        </div>

        {/* Viewport */}
        <div className="flex-1 p-6 relative overflow-hidden flex items-center justify-center">
            {chartType === 'table' ? (
                <div className="w-full h-full overflow-auto">
                    <table className="w-full text-xs text-left">
                        <thead className="bg-slate-50 text-slate-500 font-bold sticky top-0">
                            <tr>
                                {columns.map(c => <th key={c} className="p-2 border-b border-slate-200">{c}</th>)}
                            </tr>
                        </thead>
                        <tbody>
                            {filteredRows.map((r, i) => (
                                <tr key={i} className="hover:bg-slate-50 border-b border-slate-100">
                                    {r.map((v, j) => <td key={j} className="p-2">{String(v ?? '')}</td>)}
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            ) : (
                <div className="w-full h-full max-h-[400px]">
                    <ChartComp 
                        data={chartData} 
                        options={{
                            responsive: true,
                            maintainAspectRatio: false,
                            plugins: {
                                legend: { display: chartType === 'pie' }
                            }
                        }} 
                    />
                </div>
            )}
            
            {filteredRows.length === 0 && (
                <div className="absolute inset-0 bg-white/80 flex flex-col items-center justify-center gap-2">
                    <AlertCircle className="w-8 h-8 text-amber-500" />
                    <p className="text-sm font-medium text-slate-600">No data matches your filters</p>
                    <button onClick={() => setFilters({})} className="text-xs text-blue-600 hover:underline">Clear all filters</button>
                </div>
            )}
        </div>
      </div>

      {/* Filter Sidebar */}
      <div className="w-64 border-l border-slate-200 bg-slate-50 flex flex-col">
        <div className="p-3 border-b border-slate-200 bg-white flex items-center justify-between">
          <h3 className="text-xs font-bold text-slate-400 uppercase tracking-wider flex items-center gap-2">
            <Filter className="w-3.5 h-3.5" /> Filters
          </h3>
          {Object.keys(filters).length > 0 && (
              <button onClick={() => setFilters({})} className="text-[10px] text-blue-600 hover:underline">Clear</button>
          )}
        </div>
        <div className="flex-1 overflow-y-auto p-3 space-y-4">
          {dimensions.map(dim => (
            <div key={dim.index} className="space-y-1.5">
              <h4 className="text-[11px] font-semibold text-slate-700 flex items-center justify-between">
                {dim.name}
                <span className="text-[9px] text-slate-400">{uniqueValues[dim.index]?.length || 0} items</span>
              </h4>
              <div className="max-h-32 overflow-y-auto bg-white border border-slate-200 rounded p-1 space-y-0.5">
                {uniqueValues[dim.index]?.slice(0, 50).map(val => (
                  <label key={val} className="flex items-center gap-2 px-2 py-1 hover:bg-slate-50 rounded cursor-pointer group">
                    <input 
                        type="checkbox" 
                        className="w-3 h-3 rounded border-slate-300 text-blue-600 focus:ring-blue-500"
                        checked={(filters[dim.index] || []).includes(val)}
                        onChange={() => toggleFilter(dim.index, val)}
                    />
                    <span className="text-[11px] text-slate-600 truncate group-hover:text-slate-900">{String(val)}</span>
                  </label>
                ))}
                {(uniqueValues[dim.index]?.length > 50) && (
                    <p className="text-[9px] text-slate-400 px-2 py-1">Showing top 50...</p>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

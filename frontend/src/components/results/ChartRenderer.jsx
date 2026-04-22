import { useRef, useState } from 'react';
import { Bar, Line, Pie, Doughnut } from 'react-chartjs-2';
import {
  Chart as ChartJS, CategoryScale, LinearScale, BarElement, LineElement,
  PointElement, ArcElement, Title, Tooltip, Legend, Filler,
} from 'chart.js';
import { Download, BarChart2, TrendingUp, PieChart, Pin } from 'lucide-react';
import toast from 'react-hot-toast';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { dashboardsApi } from '../../services/api';

ChartJS.register(
  CategoryScale, LinearScale, BarElement, LineElement,
  PointElement, ArcElement, Title, Tooltip, Legend, Filler
);

const PALETTE = [
  '#3b82f6','#10b981','#f59e0b','#ef4444','#8b5cf6',
  '#06b6d4','#f97316','#84cc16','#ec4899','#6366f1',
];

const CHART_TYPES = [
  { id: 'bar',  Icon: BarChart2,  label: 'Bar' },
  { id: 'line', Icon: TrendingUp, label: 'Line' },
  { id: 'pie',  Icon: PieChart,   label: 'Pie' },
  { id: 'doughnut', Icon: PieChart, label: 'Doughnut' }
];

const BASE_OPTIONS = {
  responsive: true,
  maintainAspectRatio: true,
  plugins: {
    legend: { position: 'top', labels: { boxWidth: 12, font: { size: 12 } } },
    tooltip: { bodyFont: { size: 12 }, titleFont: { size: 12 } },
  },
  scales: {
    x: { ticks: { font: { size: 11 }, color: '#64748B', maxRotation: 35 }, grid: { display: false } },
    y: { ticks: { font: { size: 11 }, color: '#64748B' }, grid: { color: '#E2E8F0' } },
  },
};

const PIE_OPTIONS = {
  responsive: true,
  maintainAspectRatio: true,
  plugins: {
    legend: { position: 'right', labels: { boxWidth: 12, font: { size: 12 } } },
    tooltip: { bodyFont: { size: 12 } },
  },
};

function buildDataset(columns, rows, chartType, xAxisCol, yAxisCol) {
  const xIndex = columns.indexOf(xAxisCol) >= 0 ? columns.indexOf(xAxisCol) : 0;
  const labels = rows.map(r => String(r[xIndex] ?? ''));

  let yCols = [];
  if (yAxisCol === 'ALL') {
    yCols = columns.filter((c, i) => i !== xIndex);
  } else {
    yCols = [yAxisCol];
  }

  if (chartType === 'pie' || chartType === 'doughnut') {
    // Pie charts only make sense with a single data series
    const targetY = yCols[0] || columns[0];
    const yIndex = columns.indexOf(targetY);
    const values = rows.map(r => Number(r[yIndex]) || 0);
    return {
      labels,
      datasets: [{ data: values, backgroundColor: PALETTE, borderWidth: 1, borderColor: '#fff' }],
    };
  }

  return {
    labels,
    datasets: yCols.map((col, idx) => {
      const yIndex = columns.indexOf(col);
      const values = rows.map(r => Number(r[yIndex]) || 0);
      return {
        label: col,
        data: values,
        backgroundColor: chartType === 'line' ? `${PALETTE[idx % PALETTE.length]}22` : PALETTE[idx % PALETTE.length],
        borderColor: PALETTE[idx % PALETTE.length],
        borderWidth: 2,
        fill: chartType === 'line',
        tension: 0.3,
        pointRadius: 4,
      };
    }),
  };
}

export default function ChartRenderer({ columns, rows, defaultType = 'bar', sql, connectionId, title = 'Query Result', onDrillDown }) {
  const [chartType, setChartType] = useState(defaultType);
  const [xAxisCol, setXAxisCol] = useState(columns[0] || '');
  const [yAxisCol, setYAxisCol] = useState(columns.length > 2 ? 'ALL' : (columns[1] || columns[0]));
  const chartRef = useRef(null);
  const qc = useQueryClient();

  const { mutate: pinToDashboard, isPending: isPinning } = useMutation({
    mutationFn: () => dashboardsApi.create({
      connection_id: connectionId,
      generated_sql: sql,
      title: title,
      chart_type: chartType,
      x_axis_col: xAxisCol,
      y_axis_col: yAxisCol
    }),
    onSuccess: () => {
      toast.success('Chart pinned to dashboard!');
      qc.invalidateQueries({ queryKey: ['dashboards'] });
    },
    onError: () => toast.error('Failed to pin chart')
  });

  const dataset = buildDataset(columns, rows, chartType, xAxisCol, yAxisCol);
  
  const handleChartClick = (event, elements, chart) => {
    if (!elements.length || !onDrillDown) return;
    const element = elements[0];
    const index = element.index;
    const label = chart.data.labels[index];
    if (label) {
      onDrillDown(label);
    }
  };

  const options = {
    ...((chartType === 'pie' || chartType === 'doughnut') ? PIE_OPTIONS : BASE_OPTIONS),
    onClick: handleChartClick,
    onHover: (event, elements) => {
      event.native.target.style.cursor = elements.length ? 'pointer' : 'default';
    }
  };

  const exportPNG = () => {
    const canvas = chartRef.current?.canvas;
    if (!canvas) return;
    
    // Create a temporary canvas to draw a white background (for transparent PNGs)
    const tempCanvas = document.createElement('canvas');
    tempCanvas.width = canvas.width;
    tempCanvas.height = canvas.height;
    const ctx = tempCanvas.getContext('2d');
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(0, 0, tempCanvas.width, tempCanvas.height);
    ctx.drawImage(canvas, 0, 0);

    const link = document.createElement('a');
    link.download = `chart-${Date.now()}.png`;
    link.href = tempCanvas.toDataURL('image/png');
    link.click();
    toast.success('Chart exported as PNG');
  };

  const ChartComp = chartType === 'bar' ? Bar : chartType === 'line' ? Line : chartType === 'doughnut' ? Doughnut : Pie;

  return (
    <div className="flex flex-col h-full">
      {/* Interactive BI Controls */}
      <div className="flex flex-wrap items-center gap-4 bg-slate-50/50 p-3 rounded-lg border border-slate-200 mb-4">
        
        {/* Chart Type Selector */}
        <div className="flex items-center gap-2">
          <label className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">Type</label>
          <div className="flex bg-slate-200/50 p-0.5 rounded-md">
            {CHART_TYPES.map(({ id, Icon }) => (
              <button
                key={id}
                onClick={() => setChartType(id)}
                title={id}
                className={`p-1.5 rounded-sm transition-all ${chartType === id ? 'bg-white shadow-sm text-blue-600' : 'text-slate-500 hover:text-slate-700'}`}
              >
                <Icon className="w-4 h-4" />
              </button>
            ))}
          </div>
        </div>

        <div className="w-px h-6 bg-slate-200 hidden sm:block"></div>

        {/* Axes Mappers */}
        <div className="flex items-center gap-2">
          <label className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">X-Axis</label>
          <select 
            className="text-xs py-1 px-2 border border-slate-200 rounded bg-white text-slate-700 outline-none focus:border-blue-500 max-w-[120px] truncate" 
            value={xAxisCol} 
            onChange={e => setXAxisCol(e.target.value)}
          >
            {columns.map(c => <option key={c} value={c}>{c}</option>)}
          </select>
        </div>

        <div className="flex items-center gap-2">
          <label className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">Y-Axis</label>
          <select 
            className="text-xs py-1 px-2 border border-slate-200 rounded bg-white text-slate-700 outline-none focus:border-blue-500 max-w-[120px] truncate" 
            value={yAxisCol} 
            onChange={e => setYAxisCol(e.target.value)}
          >
            <option value="ALL">All metrics</option>
            {columns.map(c => <option key={c} value={c}>{c}</option>)}
          </select>
        </div>
        
        
        {/* Actions */}
        <div className="ml-auto flex items-center gap-2">
          {sql && connectionId && (
            <button 
              onClick={() => pinToDashboard()} 
              disabled={isPinning}
              className="flex items-center gap-1.5 text-xs font-medium text-blue-600 bg-blue-50 border border-blue-200 hover:bg-blue-100 hover:text-blue-700 px-3 py-1.5 rounded-md transition-colors shadow-sm disabled:opacity-50"
            >
              <Pin className="w-3.5 h-3.5" /> {isPinning ? 'Pinning...' : 'Pin'}
            </button>
          )}
          <button onClick={exportPNG} className="flex items-center gap-1.5 text-xs font-medium text-slate-600 bg-white border border-slate-200 hover:bg-slate-50 hover:text-slate-900 px-3 py-1.5 rounded-md transition-colors shadow-sm">
            <Download className="w-3.5 h-3.5" /> Export
          </button>
        </div>
      </div>

      {/* Chart */}
      <div className="relative" style={{ maxHeight: '340px' }}>
        <ChartComp
          ref={chartRef}
          data={dataset}
          options={options}
        />
      </div>
    </div>
  );
}

import { Clock, Database, Zap, AlertCircle, TrendingUp } from 'lucide-react';
import ChartRenderer from './ChartRenderer';
import TableView from './TableView';
import PivotTableRenderer from './PivotTableRenderer';
import VisualExplorer from './VisualExplorer';
import useQueryStore from '../../store/queryStore';
import useQuery from '../../hooks/useQuery';
import { useState, useEffect } from 'react';

function StatCard({ columns, rows }) {
  const val = rows[0]?.[0];
  const label = columns[0];
  const isNum = typeof val === 'number';
  const display = isNum ? val.toLocaleString() : String(val ?? '—');
  return (
    <div className="flex flex-col items-center justify-center py-12 gap-3">
      <span className="text-5xl font-bold text-blue-600 tracking-tight">{display}</span>
      <span className="text-sm text-slate-500 font-medium">{label}</span>
    </div>
  );
}

function EmptyState() {
  return (
    <div className="flex flex-col items-center justify-center py-12 text-slate-400 gap-3">
      <Database className="w-9 h-9 opacity-30" />
      <p className="text-sm">Query returned 0 rows</p>
      <p className="text-xs text-slate-300">Try broadening your filter criteria</p>
    </div>
  );
}

function ErrorState({ message }) {
  return (
    <div className="flex items-start gap-3 p-4 rounded-xl bg-red-50 border border-red-200">
      <AlertCircle className="w-5 h-5 text-red-500 flex-shrink-0 mt-0.5" />
      <div>
        <p className="text-sm font-semibold text-red-700 mb-1">Query error</p>
        <p className="text-xs text-red-600 font-mono leading-relaxed">{message}</p>
      </div>
    </div>
  );
}

function LoadingSkeleton() {
  return (
    <div className="card p-5 space-y-4">
      <div className="flex items-center gap-3">
        <div className="skeleton h-4 w-48 rounded" />
        <div className="skeleton h-4 w-24 rounded ml-auto" />
      </div>
      <div className="skeleton h-48 w-full rounded-lg" />
      <div className="skeleton h-4 w-32 rounded" />
    </div>
  );
}

function MetaBar({ result }) {
  const confColor = result.confidence > 0.8 ? 'text-green-500'
    : result.confidence > 0.6 ? 'text-amber-500' : 'text-red-400';

  return (
    <div className="flex flex-wrap items-center gap-3 text-xs text-slate-400">
      {result.row_count !== undefined && (
        <span className="flex items-center gap-1">
          <Database className="w-3 h-3" />
          {result.row_count.toLocaleString()} {result.row_count === 1 ? 'row' : 'rows'}
        </span>
      )}
      {result.duration_ms !== undefined && (
        <span className="flex items-center gap-1">
          <Clock className="w-3 h-3" />
          {result.duration_ms}ms
        </span>
      )}
      {result.cached && (
        <span className="flex items-center gap-1 text-green-500 font-medium">
          <Zap className="w-3 h-3" />
          cached
        </span>
      )}
      {result.confidence !== undefined && (
        <span className={`flex items-center gap-1 ${confColor} font-medium`}>
          <TrendingUp className="w-3 h-3" />
          {Math.round(result.confidence * 100)}% confidence
        </span>
      )}
    </div>
  );
}

export default function ResultsPanel() {
  const { result, error, isLoading, activeConnectionId } = useQueryStore();
  const { refine } = useQuery();
  const [activeTab, setActiveTab] = useState('data');

  // Update default tab when a new result arrives
  useEffect(() => {
    if (result) {
      if (['bar', 'line', 'pie'].includes(result.chart_type)) {
        setActiveTab('chart');
      } else {
        setActiveTab('data');
      }
    }
  }, [result]);

  if (isLoading) return <LoadingSkeleton />;
  if (error) return <ErrorState message={error} />;
  if (!result) return null;

  const { columns, rows, chart_type, explanation, truncated } = result;

  return (
    <div className="card p-5 space-y-4 fade-in">
      {explanation && (
        <p className="text-sm text-slate-600 leading-relaxed border-l-2 border-blue-200 pl-3">
          {explanation}
        </p>
      )}

      <MetaBar result={result} />

      {rows.length === 0 ? (
        <EmptyState />
      ) : chart_type === 'stat' ? (
        <StatCard columns={columns} rows={rows} />
      ) : (
        <div className="flex flex-col gap-4">
          <div className="flex items-center gap-1 border-b border-slate-200">
            <button 
              onClick={() => setActiveTab('data')} 
              className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${activeTab === 'data' ? 'border-blue-600 text-blue-700' : 'border-transparent text-slate-500 hover:text-slate-800'}`}
            >
              Raw Data
            </button>
            <button 
              onClick={() => setActiveTab('chart')} 
              className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${activeTab === 'chart' ? 'border-blue-600 text-blue-700' : 'border-transparent text-slate-500 hover:text-slate-800'}`}
            >
              Chart View
            </button>
            <button 
              onClick={() => setActiveTab('pivot')} 
              className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${activeTab === 'pivot' ? 'border-blue-600 text-blue-700' : 'border-transparent text-slate-500 hover:text-slate-800'}`}
            >
              Pivot Table
            </button>
            <button 
              onClick={() => setActiveTab('explore')} 
              className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${activeTab === 'explore' ? 'border-blue-600 text-blue-700' : 'border-transparent text-slate-500 hover:text-slate-800'}`}
            >
              Explore (BI)
            </button>
          </div>

          <div className="mt-2 min-h-[300px]">
            {activeTab === 'data' && (
              <TableView columns={columns} rows={rows} truncated={truncated} />
            )}
            {activeTab === 'chart' && (
              <ChartRenderer 
                columns={columns} 
                rows={rows} 
                defaultType={chart_type === 'table' ? 'bar' : chart_type} 
                sql={result.sql}
                connectionId={activeConnectionId}
                title={result.natural_query || 'Saved Query'}
                onDrillDown={(text) => refine(`drill down into ${text}`)}
              />
            )}
            {activeTab === 'pivot' && (
              <PivotTableRenderer columns={columns} rows={rows} />
            )}
            {activeTab === 'explore' && (
              <VisualExplorer columns={columns} column_types={result.column_types} rows={rows} />
            )}
          </div>
        </div>
      )}
    </div>
  );
}

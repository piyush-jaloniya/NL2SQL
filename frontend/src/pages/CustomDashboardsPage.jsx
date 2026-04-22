import React, { useState } from 'react';
import { useQuery as useRQ, useMutation, useQueryClient } from '@tanstack/react-query';
import { LayoutDashboard, Plus, Trash2, ArrowRight } from 'lucide-react';
import { dashboardsApi, queryApi } from '../services/api';
import toast from 'react-hot-toast';
import ChartRenderer from '../components/results/ChartRenderer';
import { Link } from 'react-router-dom';

function DashboardCard({ item, onDelete }) {
  // Fetch data for this specific pinned query
  const { data: results, isLoading, error } = useRQ({
    queryKey: ['dashboard-query', item.id],
    queryFn: () => queryApi.runSQL(item.connection_id, item.generated_sql).then(r => r.data),
    staleTime: 60000,
  });

  return (
    <div className="bg-white rounded-xl shadow-sm border border-slate-200 p-4 flex flex-col">
      <div className="flex items-center justify-between mb-4 border-b border-slate-100 pb-3">
        <h3 className="font-semibold text-slate-800 text-sm">{item.title}</h3>
        <button 
          onClick={() => onDelete(item.id)}
          className="text-slate-400 hover:text-red-500 transition-colors p-1"
          title="Remove from Dashboard"
        >
          <Trash2 className="w-4 h-4" />
        </button>
      </div>
      
      <div className="flex-1 flex flex-col justify-center min-h-[260px]">
        {isLoading ? (
          <div className="flex items-center justify-center text-slate-400 text-sm animate-pulse">Loading data...</div>
        ) : error ? (
          <div className="flex items-center justify-center text-red-500 text-xs text-center p-4">Error loading data. DB connection may be down.</div>
        ) : results && results.rows.length > 0 ? (
          <ChartRenderer 
            columns={results.columns} 
            rows={results.rows} 
            defaultType={item.chart_type} 
            // We pass standard props. Since ChartRenderer allows dynamic overrides, users can still play with it!
          />
        ) : (
          <div className="flex items-center justify-center text-slate-400 text-sm">No data returned</div>
        )}
      </div>
    </div>
  );
}

export default function CustomDashboardsPage() {
  const qc = useQueryClient();
  const { data: items = [], isLoading } = useRQ({
    queryKey: ['dashboards'],
    queryFn: () => dashboardsApi.list().then(r => r.data),
  });

  const { mutate: deleteItem } = useMutation({
    mutationFn: (id) => dashboardsApi.delete(id),
    onSuccess: () => {
      toast.success('Removed from dashboard');
      qc.invalidateQueries({ queryKey: ['dashboards'] });
    }
  });

  if (isLoading) {
    return (
      <div className="max-w-7xl mx-auto px-4 py-8">
        <h1 className="text-2xl font-bold text-slate-900 mb-6 flex items-center gap-2">
          <LayoutDashboard className="w-6 h-6 text-blue-500" />
          My Dashboard
        </h1>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {[...Array(3)].map((_, i) => <div key={i} className="skeleton h-[340px] rounded-xl" />)}
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto px-4 py-8 h-full overflow-y-auto">
      <div className="flex items-center justify-between mb-8">
        <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
          <LayoutDashboard className="w-6 h-6 text-blue-500" />
          My Dashboard
        </h1>
        {items.length > 0 && (
          <span className="text-sm font-medium text-slate-500 bg-white px-3 py-1 rounded-full border border-slate-200 shadow-sm">
            {items.length} Pinned Chart{items.length !== 1 ? 's' : ''}
          </span>
        )}
      </div>

      {items.length === 0 ? (
        <div className="flex flex-col items-center justify-center bg-white border border-slate-200 rounded-2xl p-16 shadow-sm mt-10">
          <div className="w-16 h-16 bg-blue-50 rounded-2xl flex items-center justify-center mb-6">
            <LayoutDashboard className="w-8 h-8 text-blue-500" />
          </div>
          <h2 className="text-xl font-bold text-slate-900 mb-2">Your dashboard is empty</h2>
          <p className="text-slate-500 text-center max-w-md mb-8">
            You haven't pinned any charts yet. Go to the Query workspace, run a query, and click "Pin to Dashboard" on any chart to start building your custom report.
          </p>
          <Link to="/" className="btn btn-primary gap-2 shadow-md shadow-blue-500/20">
            Go to Query Workspace <ArrowRight className="w-4 h-4" />
          </Link>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {items.map(item => (
            <DashboardCard key={item.id} item={item} onDelete={deleteItem} />
          ))}
        </div>
      )}
    </div>
  );
}

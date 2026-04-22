import { useState } from 'react';
import { Plus, Trash2, CheckCircle, XCircle, Loader, Database, TestTube } from 'lucide-react';
import { useConnections } from '../../hooks/useConnections';
import useQueryStore from '../../store/queryStore';

const DB_TYPES = [
  { value: 'sqlite',     label: 'SQLite',     needsHost: false },
  { value: 'postgresql', label: 'PostgreSQL',  needsHost: true  },
  { value: 'mysql',      label: 'MySQL',       needsHost: true  },
];

const DEFAULT_FORM = {
  name: '', db_type: 'sqlite', database_name: '',
  host: '', port: '', username: '', password: '',
};

const STATUS_BADGE = {
  ok:       <span className="badge badge-green flex items-center gap-1"><CheckCircle className="w-3 h-3" />Connected</span>,
  error:    <span className="badge badge-red flex items-center gap-1"><XCircle className="w-3 h-3" />Error</span>,
  untested: <span className="badge badge-gray">Untested</span>,
};

export default function ConnectionManager({ onClose }) {
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState(DEFAULT_FORM);
  const { connections, isLoading, create, test, remove, isCreating, isTesting } = useConnections();
  const { activeConnectionId, setActiveConnectionId } = useQueryStore();

  const needsHost = DB_TYPES.find(d => d.value === form.db_type)?.needsHost;

  const handleCreate = (e) => {
    e.preventDefault();
    const payload = {
      name: form.name,
      db_type: form.db_type,
      database_name: form.database_name,
      host: needsHost ? form.host : null,
      port: needsHost ? Number(form.port) || null : null,
      username: needsHost ? form.username : null,
      password: needsHost ? form.password : null,
    };
    create(payload, {
      onSuccess: () => { setForm(DEFAULT_FORM); setShowForm(false); }
    });
  };

  return (
    <div className="space-y-4">
      {/* Existing connections */}
      <div className="space-y-2">
        {isLoading && (
          <div className="flex items-center gap-2 text-slate-400 text-sm py-4 justify-center">
            <Loader className="w-4 h-4 animate-spin" /> Loading…
          </div>
        )}

        {!isLoading && connections.length === 0 && !showForm && (
          <div className="text-center py-8 text-slate-400 text-sm">
            <Database className="w-8 h-8 mx-auto mb-2 opacity-40" />
            <p>No connections yet</p>
          </div>
        )}

        {connections.map((conn) => (
          <div
            key={conn.id}
            onClick={() => { setActiveConnectionId(conn.id); onClose?.(); }}
            className={`flex items-center gap-3 p-3 rounded-xl border cursor-pointer transition-all ${
              activeConnectionId === conn.id
                ? 'border-blue-400 bg-blue-50 shadow-sm'
                : 'border-slate-200 hover:border-slate-300 hover:bg-slate-50'
            }`}
          >
            {/* DB icon */}
            <div className={`w-9 h-9 rounded-lg flex items-center justify-center text-xs font-bold flex-shrink-0 ${
              activeConnectionId === conn.id ? 'bg-blue-600 text-white' : 'bg-slate-100 text-slate-500'
            }`}>
              {conn.db_type === 'postgresql' ? 'PG' : conn.db_type === 'mysql' ? 'MY' : 'SQ'}
            </div>

            {/* Info */}
            <div className="flex-1 min-w-0">
              <p className="text-sm font-medium text-slate-800 truncate">{conn.name}</p>
              <p className="text-xs text-slate-400 truncate">
                {conn.db_type} · {conn.database_name}
                {conn.host ? ` · ${conn.host}` : ''}
              </p>
            </div>

            {/* Status badge */}
            <div className="flex-shrink-0">
              {STATUS_BADGE[conn.test_status || 'untested']}
            </div>

            {/* Actions */}
            <div className="flex gap-1 flex-shrink-0" onClick={e => e.stopPropagation()}>
              <button
                onClick={() => test(conn.id)}
                disabled={isTesting}
                className="btn-icon p-1.5"
                title="Test connection"
              >
                {isTesting ? <Loader className="w-3.5 h-3.5 animate-spin" /> : <TestTube className="w-3.5 h-3.5" />}
              </button>
              <button
                onClick={() => { if (window.confirm('Remove this connection?')) remove(conn.id); }}
                className="btn-icon p-1.5 text-red-400 hover:text-red-600 hover:bg-red-50"
                title="Remove"
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        ))}
      </div>

      {/* Add connection form */}
      {showForm ? (
        <form onSubmit={handleCreate} className="space-y-3 p-4 rounded-xl border border-slate-200 bg-slate-50">
          <p className="text-sm font-semibold text-slate-700">New connection</p>

          <div className="grid grid-cols-2 gap-3">
            <div className="col-span-2">
              <label className="label">Display name</label>
              <input className="input" placeholder="e.g. Production DB" value={form.name}
                onChange={e => setForm(f => ({ ...f, name: e.target.value }))} required />
            </div>

            <div className="col-span-2">
              <label className="label">Database type</label>
              <select className="input" value={form.db_type}
                onChange={e => setForm(f => ({ ...f, db_type: e.target.value }))}>
                {DB_TYPES.map(t => <option key={t.value} value={t.value}>{t.label}</option>)}
              </select>
            </div>

            <div className="col-span-2">
              <label className="label">{form.db_type === 'sqlite' ? 'File path' : 'Database name'}</label>
              <input className="input" placeholder={form.db_type === 'sqlite' ? './demo/chinook.db' : 'mydb'}
                value={form.database_name}
                onChange={e => setForm(f => ({ ...f, database_name: e.target.value }))} required />
            </div>

            {needsHost && (<>
              <div>
                <label className="label">Host</label>
                <input className="input" placeholder="localhost" value={form.host}
                  onChange={e => setForm(f => ({ ...f, host: e.target.value }))} />
              </div>
              <div>
                <label className="label">Port</label>
                <input className="input" type="number" placeholder={form.db_type === 'mysql' ? '3306' : '5432'}
                  value={form.port} onChange={e => setForm(f => ({ ...f, port: e.target.value }))} />
              </div>
              <div>
                <label className="label">Username</label>
                <input className="input" placeholder="postgres" value={form.username}
                  onChange={e => setForm(f => ({ ...f, username: e.target.value }))} />
              </div>
              <div>
                <label className="label">Password</label>
                <input className="input" type="password" value={form.password}
                  onChange={e => setForm(f => ({ ...f, password: e.target.value }))} />
              </div>
            </>)}
          </div>

          <div className="flex gap-2 pt-1">
            <button type="submit" disabled={isCreating} className="btn btn-primary flex-1">
              {isCreating ? <Loader className="w-4 h-4 animate-spin" /> : <Plus className="w-4 h-4" />}
              Add connection
            </button>
            <button type="button" onClick={() => { setShowForm(false); setForm(DEFAULT_FORM); }}
              className="btn btn-ghost">Cancel</button>
          </div>
        </form>
      ) : (
        <button onClick={() => setShowForm(true)}
          className="btn btn-outline w-full gap-2 text-slate-600">
          <Plus className="w-4 h-4" />
          Add connection
        </button>
      )}
    </div>
  );
}

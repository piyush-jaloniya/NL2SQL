import { useState } from 'react';
import { Database, ChevronDown, LogOut, User, Settings, BarChart2 } from 'lucide-react';
import { Link, useLocation } from 'react-router-dom';
import useAuthStore from '../../store/authStore';
import useQueryStore from '../../store/queryStore';
import { useConnections } from '../../hooks/useConnections';

export default function Navbar({ onConnectionsClick }) {
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const { user, logout } = useAuthStore();
  const { activeConnectionId, setActiveConnectionId } = useQueryStore();
  const { connections } = useConnections();
  const location = useLocation();

  const activeConn = connections.find(c => c.id === activeConnectionId);

  return (
    <header className="h-14 bg-white border-b border-slate-200 flex items-center px-4 gap-3 z-20 flex-shrink-0">
      {/* Logo */}
      <Link to="/" className="flex items-center gap-2 mr-2">
        <div className="w-7 h-7 rounded-lg bg-blue-600 flex items-center justify-center">
          <Database className="w-4 h-4 text-white" />
        </div>
        <span className="font-bold text-slate-900 text-sm hidden sm:block">NL2SQL</span>
      </Link>

      {/* Nav links */}
      <nav className="flex items-center gap-1 mr-auto h-full">
        <Link
          to="/"
          className={`px-3 py-4 text-sm transition-colors border-b-2 h-full flex items-center ${
            location.pathname === '/' ? 'border-blue-600 font-bold text-slate-900' : 'border-transparent text-slate-500 font-medium hover:text-slate-900 hover:border-slate-300'
          }`}
        >
          Query
        </Link>
        <div className="relative group h-full flex items-center">
          <Link
            to="/history"
            className={`px-3 py-4 text-sm transition-colors border-b-2 h-full flex items-center ${
              location.pathname === '/history' ? 'border-blue-600 font-bold text-slate-900' : 'border-transparent text-slate-500 font-medium hover:text-slate-900 hover:border-slate-300'
            }`}
          >
            History
          </Link>
          <div className="absolute top-full left-0 hidden group-hover:block w-40 bg-white border border-slate-200 shadow-lg rounded-xl overflow-hidden z-50">
            <Link to="/history?tab=recent" className="block px-4 py-2.5 text-sm text-slate-700 hover:bg-slate-50 hover:text-blue-600 border-b border-slate-100 transition-colors">Recent Queries</Link>
            <Link to="/history?tab=saved" className="block px-4 py-2.5 text-sm text-slate-700 hover:bg-slate-50 hover:text-blue-600 transition-colors">Saved Queries</Link>
          </div>
        </div>
        <Link
          to="/analytics"
          className={`px-3 py-4 text-sm transition-colors border-b-2 h-full flex items-center ${
            location.pathname === '/analytics' ? 'border-blue-600 font-bold text-slate-900' : 'border-transparent text-slate-500 font-medium hover:text-slate-900 hover:border-slate-300'
          }`}
        >
          Analytics
        </Link>
        <Link
          to="/dashboards"
          className={`px-3 py-4 text-sm transition-colors border-b-2 h-full flex items-center ${
            location.pathname === '/dashboards' ? 'border-blue-600 font-bold text-slate-900' : 'border-transparent text-slate-500 font-medium hover:text-slate-900 hover:border-slate-300'
          }`}
        >
          Dashboards
        </Link>
        <Link
          to="/logs"
          className={`px-3 py-4 text-sm transition-colors border-b-2 h-full flex items-center ${
            location.pathname === '/logs' ? 'border-blue-600 font-bold text-slate-900' : 'border-transparent text-slate-500 font-medium hover:text-slate-900 hover:border-slate-300'
          }`}
        >
          Audit Logs
        </Link>
      </nav>

      {/* Connection selector */}
      <button
        onClick={onConnectionsClick}
        className="flex items-center gap-2 px-3 py-1.5 rounded-lg border border-slate-200 hover:border-blue-300 hover:bg-blue-50 transition-all text-sm"
      >
        <div className={`w-2 h-2 rounded-full ${activeConn ? 'bg-green-500' : 'bg-slate-300'}`} />
        <span className="text-slate-700 max-w-[140px] truncate">
          {activeConn ? activeConn.name : 'Select database'}
        </span>
        <ChevronDown className="w-3.5 h-3.5 text-slate-400" />
      </button>

      {/* User menu */}
      <div className="relative">
        <button
          onClick={() => setUserMenuOpen(o => !o)}
          className="flex items-center gap-2 px-3 py-1.5 rounded-lg hover:bg-slate-100 transition-colors"
        >
          <div className="w-7 h-7 rounded-full bg-blue-600 flex items-center justify-center text-white text-xs font-bold">
            {user?.email?.[0]?.toUpperCase() || 'U'}
          </div>
          <ChevronDown className="w-3.5 h-3.5 text-slate-400" />
        </button>

        {userMenuOpen && (
          <div className="absolute right-0 top-full mt-1 w-52 bg-white border border-slate-200 rounded-xl shadow-lg py-1 z-50">
            <div className="px-3 py-2 border-b border-slate-100">
              <p className="text-xs font-medium text-slate-900 truncate">{user?.email}</p>
            </div>
            <button
              onClick={() => { setUserMenuOpen(false); logout(); }}
              className="flex items-center gap-2 w-full px-3 py-2 text-sm text-red-600 hover:bg-red-50 transition-colors"
            >
              <LogOut className="w-4 h-4" /> Sign out
            </button>
          </div>
        )}
      </div>
    </header>
  );
}

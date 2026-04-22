import { BrowserRouter, Routes, Route, Navigate, useLocation } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { Toaster } from 'react-hot-toast';
import { useState } from 'react';
import Navbar from './components/layout/Navbar';
import Dashboard from './pages/Dashboard';
import HistoryPage from './pages/HistoryPage';
import AnalyticsPage from './pages/AnalyticsPage';
import LogsPage from './pages/LogsPage';
import CustomDashboardsPage from './pages/CustomDashboardsPage';
import { LoginPage, RegisterPage } from './pages/AuthPages';

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1, staleTime: 30000 } },
});

function RequireAuth({ children }) {
  const token = localStorage.getItem('nl2sql_token');
  const location = useLocation();
  if (!token) return <Navigate to="/login" state={{ from: location }} replace />;
  return children;
}

function AppShell() {
  const [connOpen, setConnOpen] = useState(false);
  return (
    <div className="h-screen flex flex-col overflow-hidden">
      <Navbar onConnectionsClick={() => setConnOpen(true)} />
      <div className="flex-1 overflow-hidden">
        <Routes>
          <Route path="/" element={<Dashboard connOpen={connOpen} setConnOpen={setConnOpen} onConnectionsClick={() => setConnOpen(true)} />} />
          <Route path="/history" element={<div className="h-full overflow-y-auto bg-slate-50"><HistoryPage /></div>} />
          <Route path="/analytics" element={<div className="h-full overflow-y-auto bg-slate-50"><AnalyticsPage /></div>} />
          <Route path="/dashboards" element={<div className="h-full overflow-y-auto bg-slate-50"><CustomDashboardsPage /></div>} />
          <Route path="/logs" element={<div className="h-full overflow-y-auto bg-slate-50"><LogsPage /></div>} />
        </Routes>
      </div>
    </div>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/*" element={<RequireAuth><AppShell /></RequireAuth>} />
        </Routes>
      </BrowserRouter>
      <Toaster
        position="bottom-right"
        toastOptions={{
          duration: 3500,
          style: { fontSize: '13px', maxWidth: '380px' },
          success: { iconTheme: { primary: '#16a34a', secondary: '#fff' } },
          error:   { iconTheme: { primary: '#dc2626', secondary: '#fff' } },
        }}
      />
    </QueryClientProvider>
  );
}

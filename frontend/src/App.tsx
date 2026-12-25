import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './lib/auth';
import { ErrorBoundary } from './components/ErrorBoundary';
import { Layout } from './components/Layout';
import { Spinner } from './components/ui';
import { LoginPage } from './pages/LoginPage';
import { DashboardPage } from './pages/DashboardPage';
import { ShedsPage } from './pages/ShedsPage';
import { LivestockPage } from './pages/LivestockPage';
import { EggsPage } from './pages/EggsPage';
import { WeightsPage } from './pages/WeightsPage';
import { FeedPage } from './pages/FeedPage';
import { HealthPage } from './pages/HealthPage';
import { HatcheryPage } from './pages/HatcheryPage';
import { SalesPage } from './pages/SalesPage';
import { FinancePage } from './pages/FinancePage';
import { AlertsPage } from './pages/AlertsPage';
import { ReportsPage } from './pages/ReportsPage';
import { AdminPage } from './pages/AdminPage';

const Protected: React.FC<{
  children: React.ReactNode;
  roles?: ('admin' | 'manager' | 'worker')[];
}> = ({ children, roles }) => {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50">
        <Spinner label="Starting PoultryPro..." />
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  if (roles && !roles.includes(user.role)) return <Navigate to="/" replace />;
  return <Layout>{children}</Layout>;
};

export const App: React.FC = () => (
  <ErrorBoundary>
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/" element={<Protected><DashboardPage /></Protected>} />
          <Route path="/sheds" element={<Protected><ShedsPage /></Protected>} />
          <Route path="/livestock" element={<Protected><LivestockPage /></Protected>} />
          <Route path="/eggs" element={<Protected><EggsPage /></Protected>} />
          <Route path="/weights" element={<Protected><WeightsPage /></Protected>} />
          <Route path="/feed" element={<Protected><FeedPage /></Protected>} />
          <Route path="/health" element={<Protected><HealthPage /></Protected>} />
          <Route path="/hatchery" element={<Protected><HatcheryPage /></Protected>} />
          <Route path="/sales" element={<Protected><SalesPage /></Protected>} />
          <Route path="/finance" element={<Protected roles={['admin', 'manager']}><FinancePage /></Protected>} />
          <Route path="/alerts" element={<Protected><AlertsPage /></Protected>} />
          <Route path="/reports" element={<Protected roles={['admin', 'manager']}><ReportsPage /></Protected>} />
          <Route path="/admin" element={<Protected roles={['admin']}><AdminPage /></Protected>} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  </ErrorBoundary>
);

export default App;

import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { useBackendHealth } from './hooks/useBackendHealth';
import { useTheme } from './hooks/useTheme';
import { AppLayout } from './layouts/AppLayout';
import { ComparisonHistoryPage } from './pages/ComparisonHistoryPage';
import { ComparisonResultsPage } from './pages/ComparisonResultsPage';
import { DashboardPage } from './pages/DashboardPage';
import { LandingPage } from './pages/LandingPage';
import { NewComparisonPage } from './pages/NewComparisonPage';
import { PrintReportPage } from './pages/PrintReportPage';
import { ReportsPage } from './pages/ReportsPage';
import { SettingsPage } from './pages/SettingsPage';

export function AppRoutes() {
  const { theme, setTheme, toggleTheme } = useTheme();
  const healthState = useBackendHealth();

  return (
    <Routes>
      <Route
        path="/"
        element={
          <LandingPage
            theme={theme}
            onToggleTheme={toggleTheme}
            healthState={healthState}
            onRefreshHealth={healthState.refresh}
          />
        }
      />

      <Route
        element={
          <AppLayout
            theme={theme}
            onToggleTheme={toggleTheme}
            healthState={healthState}
            onRefreshHealth={healthState.refresh}
          />
        }
      >
        <Route
          path="dashboard"
          element={
            <DashboardPage
              healthState={healthState}
              onRefreshHealth={healthState.refresh}
            />
          }
        />
        <Route
          path="compare/new"
          element={<NewComparisonPage healthState={healthState} />}
        />
        <Route
          path="workspaces/:workspaceId/comparisons/:comparisonId"
          element={<ComparisonResultsPage />}
        />
        <Route path="history" element={<ComparisonHistoryPage />} />
        <Route path="reports" element={<ReportsPage />} />
        <Route
          path="settings"
          element={
            <SettingsPage
              theme={theme}
              onSetTheme={setTheme}
              healthState={healthState}
              onRefreshHealth={healthState.refresh}
            />
          }
        />
      </Route>

      <Route
        path="workspaces/:workspaceId/comparisons/:comparisonId/print"
        element={<PrintReportPage />}
      />

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  );
}

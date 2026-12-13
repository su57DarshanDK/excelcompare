import { useCallback, useState } from 'react';
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom';
import {
  CinematicIntro,
  shouldShowCinematicIntro,
} from './components/CinematicIntro';
import { useBackendHealth } from './hooks/useBackendHealth';
import { useTheme } from './hooks/useTheme';
import { SidebarLayout } from './layouts/SidebarLayout';
import { CompareWorkspacePage } from './pages/CompareWorkspacePage';
import { ComparisonHistoryPage } from './pages/ComparisonHistoryPage';
import { DashboardPage } from './pages/DashboardPage';
import { PrintReportPage } from './pages/PrintReportPage';

export function AppRoutes() {
  const { theme, toggleTheme } = useTheme();
  const healthState = useBackendHealth();
  const location = useLocation();

  const [showIntro, setShowIntro] = useState<boolean>(() =>
    shouldShowCinematicIntro(location.pathname)
  );

  const handleIntroComplete = useCallback(() => {
    setShowIntro(false);
  }, []);

  return (
    <>
      {showIntro && <CinematicIntro onComplete={handleIntroComplete} />}

      <Routes>
        <Route
          element={
            <SidebarLayout
              theme={theme}
              onToggleTheme={toggleTheme}
              healthState={healthState}
              onRefreshHealth={healthState.refresh}
            />
          }
        >
          <Route index element={<DashboardPage />} />
          <Route path="dashboard" element={<DashboardPage />} />
          <Route
            path="compare"
            element={<CompareWorkspacePage healthState={healthState} />}
          />
          <Route path="history" element={<ComparisonHistoryPage />} />
        </Route>

        <Route
          path="workspaces/:workspaceId/comparisons/:comparisonId/print"
          element={<PrintReportPage />}
        />

        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Routes>
    </>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  );
}

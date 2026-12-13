import { useState } from 'react';
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom';
import {
  ArrowLeft,
  FileSpreadsheet,
  GitCompareArrows,
  History,
  LayoutDashboard,
  Menu,
  Moon,
  Settings,
  Shield,
  Sun,
  X,
} from 'lucide-react';
import { BrandMark } from '../assets/brandLogo';
import { ParticleCanvas } from '../components/ParticleCanvas';
import { StatusPill } from '../components/ui/StatusPill';
import type { BackendHealthState } from '../hooks/useBackendHealth';
import type { ThemeMode } from '../hooks/useTheme';
import { cn } from '../utils/cn';

interface AppLayoutProps {
  theme: ThemeMode;
  onToggleTheme: () => void;
  healthState: BackendHealthState;
  onRefreshHealth: () => void;
}

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/compare/new', label: 'New Comparison', icon: GitCompareArrows, end: false },
  { to: '/history', label: 'Comparison History', icon: History, end: false },
  { to: '/reports', label: 'Reports', icon: FileSpreadsheet, end: false },
  { to: '/settings', label: 'Settings', icon: Settings, end: false },
];

const PAGE_TITLES: Record<string, { title: string; subtitle: string }> = {
  '/dashboard': {
    title: 'Workspace Dashboard',
    subtitle: 'System readiness, security boundaries, and audit overview',
  },
  '/compare/new': {
    title: 'New Comparison',
    subtitle: 'Stage November / File A and December / File B workbooks',
  },
  '/history': {
    title: 'Comparison History',
    subtitle: 'Audited reconciliation runs stored in local SQLite metadata',
  },
  '/reports': {
    title: 'Reports',
    subtitle: 'Excel (OpenPyXL), PDF (ReportLab), and print-ready exports',
  },
  '/settings': {
    title: 'Settings',
    subtitle: 'Appearance, backend connectivity, and upload security policies',
  },
};

export function AppLayout({
  theme,
  onToggleTheme,
  healthState,
  onRefreshHealth,
}: AppLayoutProps) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const location = useLocation();
  const pageMeta = location.pathname.includes('/comparisons/')
    ? {
        title: 'Comparison Audit Results',
        subtitle: 'Duplicate-aware reconciliation outcomes and source row audit trail',
      }
    : (PAGE_TITLES[location.pathname] ?? PAGE_TITLES['/dashboard']);
  const particleIntensity =
    location.pathname === '/dashboard' ? 'dashboard' : 'workspace';

  return (
    <div className="relative min-h-screen bg-[#f6f7f9] text-zinc-950 dark:bg-[#060608] dark:text-zinc-100">
      {/* Intensity-calibrated 3D particle & grid backdrop */}
      <div className="pointer-events-none fixed inset-0 z-0">
        <ParticleCanvas theme={theme} variant={particleIntensity} />
      </div>

      {/* Mobile Sidebar Backdrop */}
      {mobileMenuOpen && (
        <div
          className="fixed inset-0 z-40 bg-zinc-950/60 backdrop-blur-xs lg:hidden"
          onClick={() => setMobileMenuOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* Layered Solid Sidebar */}
      <aside
        className={cn(
          'fixed inset-y-0 left-0 z-50 flex w-68 flex-col border-r border-zinc-200/90 bg-white shadow-[4px_0_24px_-12px_rgba(9,9,11,0.08)] transition-transform duration-200 ease-out dark:border-zinc-800/90 dark:bg-[#0a0b0f] dark:shadow-[6px_0_32px_-12px_rgba(0,0,0,0.75)] lg:translate-x-0',
          mobileMenuOpen ? 'translate-x-0' : '-translate-x-full'
        )}
      >
        {/* Brand Header */}
        <div className="flex h-16 items-center justify-between border-b border-zinc-100 px-5 dark:border-zinc-800/80">
          <Link to="/" className="group flex items-center gap-3">
            <BrandMark className="h-9 w-9 shrink-0 transition-transform duration-200 group-hover:scale-105" />
            <div>
              <div className="flex items-center gap-1.5">
                <span className="font-display text-sm font-bold tracking-tight text-zinc-950 dark:text-white">
                  EXCELCOMPARE
                </span>
                <span className="rounded-md bg-red-500/10 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-red-600 dark:text-rose-400">
                  v0.1
                </span>
              </div>
              <p className="text-[11px] text-zinc-500 dark:text-zinc-400">
                Audit &amp; Reconciliation
              </p>
            </div>
          </Link>

          <button
            type="button"
            className="rounded-lg p-1.5 text-zinc-500 hover:bg-zinc-100 lg:hidden dark:text-zinc-400 dark:hover:bg-zinc-800"
            onClick={() => setMobileMenuOpen(false)}
            aria-label="Close navigation menu"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Navigation Links with Depth & Active Motion */}
        <nav className="flex-1 space-y-1.5 overflow-y-auto px-3 py-5" aria-label="Main Navigation">
          <p className="mb-2.5 px-3 text-[11px] font-semibold uppercase tracking-wider text-zinc-400 dark:text-zinc-500">
            Workspace
          </p>
          {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              onClick={() => setMobileMenuOpen(false)}
              className={({ isActive }) =>
                cn(
                  'group relative flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition-all duration-200 ease-out',
                  isActive
                    ? 'translate-x-0.5 border border-red-200/80 bg-gradient-to-r from-red-50 via-rose-50/70 to-white text-red-700 shadow-[0_2px_10px_-4px_rgba(220,38,38,0.18),inset_0_1px_0_rgba(255,255,255,0.9)] dark:border-red-500/25 dark:from-red-500/18 dark:via-rose-500/10 dark:to-zinc-900/60 dark:text-rose-300 dark:shadow-[0_4px_16px_-6px_rgba(225,29,72,0.28),inset_0_1px_0_rgba(255,255,255,0.06)]'
                    : 'border border-transparent text-zinc-600 hover:translate-x-0.5 hover:bg-zinc-100/90 hover:text-zinc-950 dark:text-zinc-400 dark:hover:bg-zinc-900/90 dark:hover:text-zinc-100'
                )
              }
            >
              {({ isActive }) => (
                <>
                  <span
                    aria-hidden="true"
                    className={cn(
                      'absolute left-0 top-2 bottom-2 w-1 rounded-r-full transition-all duration-200',
                      isActive
                        ? 'bg-gradient-to-b from-red-500 to-rose-600 opacity-100'
                        : 'bg-zinc-400 opacity-0 group-hover:opacity-40'
                    )}
                  />
                  <Icon className="h-4 w-4 shrink-0 transition-transform duration-200 group-hover:scale-105" />
                  <span>{label}</span>
                </>
              )}
            </NavLink>
          ))}

          <div className="pt-4">
            <Link
              to="/"
              onClick={() => setMobileMenuOpen(false)}
              className="group flex items-center gap-2.5 rounded-xl px-3.5 py-2 text-xs font-medium text-zinc-500 transition-all duration-150 hover:translate-x-0.5 hover:bg-zinc-100 hover:text-zinc-900 dark:text-zinc-400 dark:hover:bg-zinc-900 dark:hover:text-zinc-200"
            >
              <ArrowLeft className="h-3.5 w-3.5 transition-transform duration-150 group-hover:-translate-x-0.5" />
              <span>Back to Overview</span>
            </Link>
          </div>
        </nav>

        {/* Sidebar Privacy Footer */}
        <div className="border-t border-zinc-100 p-4 dark:border-zinc-800/80">
          <div className="rounded-xl border border-zinc-200/80 bg-zinc-50 p-3.5 shadow-2xs dark:border-zinc-800 dark:bg-zinc-900/90">
            <div className="flex items-center gap-2 text-xs font-semibold text-zinc-800 dark:text-zinc-200">
              <Shield className="h-3.5 w-3.5 text-red-500" />
              <span>Source Immutability</span>
            </div>
            <p className="mt-1 text-[11px] leading-relaxed text-zinc-500 dark:text-zinc-400">
              Uploaded workbooks stay read-only in isolated temporary workspaces and are never modified or exposed publicly.
            </p>
          </div>
        </div>
      </aside>

      {/* Main Content Shell */}
      <div className="relative z-10 flex min-h-screen flex-col lg:pl-68">
        {/* Controlled Glass Top Bar */}
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-zinc-200/80 bg-white/85 px-4 backdrop-blur-md sm:px-8 dark:border-zinc-800/80 dark:bg-[#060608]/85">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              className="rounded-lg border border-zinc-200 bg-white p-2 text-zinc-600 hover:bg-zinc-100 lg:hidden dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300 dark:hover:bg-zinc-800"
              aria-label="Open navigation menu"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div>
              <h1 className="font-display text-base font-semibold tracking-tight text-zinc-950 dark:text-white">
                {pageMeta.title}
              </h1>
              <p className="hidden text-xs text-zinc-500 sm:block dark:text-zinc-400">
                {pageMeta.subtitle}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <StatusPill
              status={healthState.status}
              latencyMs={healthState.latencyMs}
              onClick={onRefreshHealth}
            />
            <button
              type="button"
              onClick={onToggleTheme}
              aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}
              className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-zinc-200 bg-white text-zinc-600 shadow-2xs transition-all hover:bg-zinc-100 hover:text-zinc-950 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300 dark:hover:bg-zinc-800 dark:hover:text-white cursor-pointer"
            >
              {theme === 'dark' ? (
                <Sun className="h-4 w-4" />
              ) : (
                <Moon className="h-4 w-4" />
              )}
            </button>
          </div>
        </header>

        {/* Page Outlet */}
        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-8 sm:py-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}

import { useState } from 'react';
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom';
import {
  GitCompareArrows,
  History,
  LayoutDashboard,
  Menu,
  Moon,
  Sun,
  X,
} from 'lucide-react';
import { BrandMark } from '../assets/brandLogo';
import { ParticleCanvas } from '../components/ParticleCanvas';
import { StatusPill } from '../components/ui/StatusPill';
import type { BackendHealthState } from '../hooks/useBackendHealth';
import type { ThemeMode } from '../hooks/useTheme';
import { cn } from '../utils/cn';

interface SidebarLayoutProps {
  theme: ThemeMode;
  onToggleTheme: () => void;
  healthState: BackendHealthState;
  onRefreshHealth: () => void;
}

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/compare', label: 'Compare Files', icon: GitCompareArrows, end: false },
  { to: '/history', label: 'Comparison History', icon: History, end: false },
];

export function SidebarLayout({
  theme,
  onToggleTheme,
  healthState,
  onRefreshHealth,
}: SidebarLayoutProps) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const location = useLocation();

  const pageTitle =
    location.pathname === '/' || location.pathname === '/dashboard'
      ? 'Dashboard'
      : location.pathname === '/history'
        ? 'Comparison History'
        : 'Compare Files';

  return (
    <div className="relative min-h-screen bg-[#f6f7f9] text-zinc-950 dark:bg-[#060608] dark:text-zinc-100">
      <div className="pointer-events-none fixed inset-0 z-0">
        <ParticleCanvas theme={theme} variant="workspace" />
      </div>

      {mobileMenuOpen && (
        <div
          className="fixed inset-0 z-40 bg-zinc-950/60 backdrop-blur-xs lg:hidden"
          onClick={() => setMobileMenuOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* Left Sidebar Navigation: ONLY Dashboard, Compare Files, Comparison History */}
      <aside
        className={cn(
          'fixed inset-y-0 left-0 z-50 flex w-64 flex-col border-r border-zinc-200/90 bg-white shadow-[4px_0_24px_-12px_rgba(9,9,11,0.08)] transition-transform duration-200 ease-out dark:border-zinc-800/90 dark:bg-[#0a0b0f] dark:shadow-[6px_0_32px_-12px_rgba(0,0,0,0.75)] lg:translate-x-0',
          mobileMenuOpen ? 'translate-x-0' : '-translate-x-full'
        )}
      >
        <div className="flex h-16 items-center justify-between border-b border-zinc-100 px-5 dark:border-zinc-800/80">
          <Link to="/dashboard" className="group flex items-center gap-3">
            <BrandMark className="h-9 w-9 shrink-0 transition-transform duration-200 group-hover:scale-105" />
            <div>
              <span className="font-display text-sm font-bold tracking-tight text-zinc-950 dark:text-white">
                EXCELCOMPARE
              </span>
              <p className="text-[11px] text-zinc-500 dark:text-zinc-400">
                Missing Records Finder
              </p>
            </div>
          </Link>

          <button
            type="button"
            onClick={() => setMobileMenuOpen(false)}
            className="rounded-lg p-1.5 text-zinc-500 hover:bg-zinc-100 lg:hidden dark:text-zinc-400 dark:hover:bg-zinc-800"
            aria-label="Close navigation menu"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 space-y-1.5 px-3 py-5" aria-label="Main Navigation">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isDashboardRootActive =
              item.to === '/dashboard' && location.pathname === '/';

            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={() => setMobileMenuOpen(false)}
                className={({ isActive }) =>
                  cn(
                    'flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition-all duration-150',
                    isActive || isDashboardRootActive
                      ? 'border border-red-200/80 bg-gradient-to-r from-red-50 via-rose-50/70 to-white text-red-700 shadow-xs dark:border-red-500/25 dark:from-red-500/18 dark:via-rose-500/10 dark:to-zinc-900/60 dark:text-rose-300'
                      : 'border border-transparent text-zinc-600 hover:bg-zinc-100/90 hover:text-zinc-950 dark:text-zinc-400 dark:hover:bg-zinc-900/90 dark:hover:text-zinc-100'
                  )
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="border-t border-zinc-100 p-4 text-[11px] text-zinc-500 dark:border-zinc-800/80 dark:text-zinc-400">
          File A (Master) vs File B (Secondary) · Read-only uploads
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="relative z-10 flex min-h-screen flex-col lg:pl-64">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-zinc-200/80 bg-white/85 px-4 backdrop-blur-md sm:px-8 dark:border-zinc-800/80 dark:bg-[#060608]/85">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              className="rounded-lg border border-zinc-200 p-2 text-zinc-600 hover:bg-zinc-100 lg:hidden dark:border-zinc-800 dark:text-zinc-300 dark:hover:bg-zinc-900"
              aria-label="Open navigation menu"
            >
              <Menu className="h-4 w-4" />
            </button>
            <h2 className="font-display text-base font-bold tracking-tight text-zinc-950 dark:text-white">
              {pageTitle}
            </h2>
          </div>

          <div className="flex items-center gap-2.5">
            <div className="hidden sm:inline-flex">
              <StatusPill
                status={healthState.status}
                latencyMs={healthState.latencyMs}
                onClick={onRefreshHealth}
              />
            </div>

            <button
              type="button"
              onClick={onToggleTheme}
              aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}
              className="inline-flex h-9 w-9 items-center justify-center rounded-xl border border-zinc-200 bg-white text-zinc-600 transition-colors hover:bg-zinc-100 hover:text-zinc-950 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300 dark:hover:bg-zinc-800 cursor-pointer"
            >
              {theme === 'dark' ? (
                <Sun className="h-4 w-4 text-amber-400" />
              ) : (
                <Moon className="h-4 w-4 text-zinc-700" />
              )}
            </button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:px-8">
          <div key={location.pathname} className="animate-page-enter">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}

import { useState } from 'react';
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom';
import {
  GitCompareArrows,
  History,
  LayoutDashboard,
  Menu,
  Moon,
  ShieldCheck,
  Sun,
  X,
} from 'lucide-react';
import { BrandMark } from '../assets/brandLogo';
import { KineticGrid } from '../components/KineticGrid';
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
    <div className="relative min-h-screen bg-[#F0EEE8] text-[#171B1D] dark:bg-[radial-gradient(ellipse_at_top_right,_#282F33_0%,_#1D2225_52%,_#171B1D_100%)] dark:text-[#F0EEE8]">
      {/* Interactive Kinetic Grid Background */}
      <div className="pointer-events-none fixed inset-0 z-0">
        <KineticGrid theme={theme} />
      </div>

      {mobileMenuOpen && (
        <div
          className="fixed inset-0 z-40 bg-[#171B1D]/75 backdrop-blur-xs lg:hidden"
          onClick={() => setMobileMenuOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* Pearl (light) / Graphite (dark) Sidebar separated cleanly from canvas */}
      <aside
        className={cn(
          'fixed inset-y-0 left-0 z-50 flex w-68 flex-col border-r border-[#D9DDE0] bg-[#FAF9F5]/96 backdrop-blur-xl shadow-[8px_0_32px_-12px_rgba(23,27,29,0.12)] transition-transform duration-200 ease-out dark:border-[#D9DDE0]/20 dark:bg-[#23282B]/96 dark:shadow-[10px_0_40px_-10px_rgba(9,12,14,0.78)] lg:translate-x-0',
          mobileMenuOpen ? 'translate-x-0' : '-translate-x-full'
        )}
      >
        {/* Subtle Champagne luxury top-edge hairline */}
        <div
          aria-hidden="true"
          className="pointer-events-none h-[2px] w-full bg-gradient-to-r from-transparent via-[#C6AD83]/60 to-transparent"
        />

        {/* Brand Header */}
        <div className="flex h-16 items-center justify-between border-b border-[#D9DDE0]/85 px-5 dark:border-[#D9DDE0]/16">
          <Link to="/dashboard" className="group flex items-center gap-3">
            <div className="relative flex h-9 w-9 shrink-0 items-center justify-center rounded-xl shadow-[0_2px_16px_-4px_rgba(96,121,106,0.38)] transition-transform duration-200 group-hover:scale-105">
              <BrandMark className="h-9 w-9" />
            </div>
            <div>
              <div className="flex items-center gap-1.5">
                <span className="font-display text-sm font-bold tracking-tight text-[#171B1D] dark:text-[#F0EEE8]">
                  EXCELCOMPARE
                </span>
              </div>
              <p className="text-[11px] font-medium text-[#5E676E] dark:text-[#B4BDC3]">
                Master Reconciliation
              </p>
            </div>
          </Link>

          <button
            type="button"
            onClick={() => setMobileMenuOpen(false)}
            className="rounded-lg p-1.5 text-[#5E676E] hover:bg-[#F0EEE8] lg:hidden dark:text-[#B4BDC3] dark:hover:bg-[#303638]"
            aria-label="Close navigation menu"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Navigation Links */}
        <nav className="flex-1 space-y-1.5 px-3.5 py-6" aria-label="Main Navigation">
          <p className="mb-3 px-3 font-mono text-[10px] font-semibold tracking-widest text-[#5E676E] uppercase dark:text-[#9FA8AE]">
            Workspace
          </p>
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
                className={({ isActive }) => {
                  const active = isActive || isDashboardRootActive;
                  return cn(
                    'group relative flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition-all duration-200 ease-out',
                    active
                      ? 'translate-x-0.5 border border-[#60796A]/45 bg-gradient-to-r from-[#E6ECE7] via-[#F0EEE8] to-[#FFFFFF] text-[#171B1D] shadow-[0_2px_12px_-4px_rgba(96,121,106,0.24)] dark:border-[#A8BBAE]/55 dark:from-[#60796A]/35 dark:via-[#343B3E] dark:to-[#292F32] dark:text-[#F0EEE8] dark:shadow-[0_4px_18px_-6px_rgba(168,187,174,0.28)]'
                      : 'border border-transparent text-[#5E676E] hover:translate-x-0.5 hover:bg-[#F0EEE8]/90 hover:text-[#171B1D] dark:text-[#B4BDC3] dark:hover:bg-[#303638]/85 dark:hover:text-[#F0EEE8]'
                  );
                }}
              >
                {({ isActive }) => {
                  const active = isActive || isDashboardRootActive;
                  return (
                    <>
                      <span
                        className={cn(
                          'flex h-7 w-7 items-center justify-center rounded-lg transition-colors',
                          active
                            ? 'bg-[#60796A]/18 text-[#60796A] dark:bg-[#A8BBAE]/24 dark:text-[#BBD0C2]'
                            : 'text-[#5E676E] group-hover:text-[#171B1D] dark:text-[#9FA8AE] dark:group-hover:text-[#F0EEE8]'
                        )}
                      >
                        <Icon className="h-4 w-4 shrink-0" />
                      </span>
                      <span className="truncate">{item.label}</span>
                      {active && (
                        <span
                          aria-hidden="true"
                          className="ml-auto h-1.5 w-1.5 rounded-full bg-[#60796A] shadow-[0_0_8px_rgba(168,187,174,0.9)] dark:bg-[#BBD0C2]"
                        />
                      )}
                    </>
                  );
                }}
              </NavLink>
            );
          })}
        </nav>

        {/* Minimal Footer */}
        <div className="border-t border-[#D9DDE0]/85 px-5 py-4 dark:border-[#D9DDE0]/16">
          <div className="flex items-center gap-2 text-[11px] font-medium text-[#5E676E] dark:text-[#B4BDC3]">
            <ShieldCheck className="h-3.5 w-3.5 shrink-0 text-[#60796A] dark:text-[#A8BBAE]" />
            <span>Read-only local processing</span>
          </div>
        </div>
      </aside>

      {/* Main Content Shell */}
      <div className="relative z-10 flex min-h-screen flex-col lg:pl-68">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-[#D9DDE0] bg-[#FAF9F5]/90 px-4 backdrop-blur-xl sm:px-8 dark:border-[#D9DDE0]/18 dark:bg-[#22272A]/85">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              className="rounded-xl border border-[#D9DDE0] p-2 text-[#303638] hover:bg-[#F0EEE8] lg:hidden dark:border-[#89939A]/35 dark:text-[#D9DDE0] dark:hover:bg-[#303638]"
              aria-label="Open navigation menu"
            >
              <Menu className="h-4 w-4" />
            </button>
            <h2 className="font-display text-base font-bold tracking-tight text-[#171B1D] dark:text-[#F0EEE8]">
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
              className="inline-flex h-9 w-9 items-center justify-center rounded-xl border border-[#D9DDE0] bg-[#FFFFFF] text-[#303638] transition-colors hover:border-[#C6AD83]/70 hover:bg-[#F0EEE8] hover:text-[#171B1D] dark:border-[#89939A]/35 dark:bg-[#303638]/85 dark:text-[#D9DDE0] dark:hover:border-[#C6AD83]/50 dark:hover:bg-[#303638] dark:hover:text-[#F0EEE8] cursor-pointer"
            >
              {theme === 'dark' ? (
                <Sun className="h-4 w-4 text-[#C6AD83]" />
              ) : (
                <Moon className="h-4 w-4 text-[#303638]" />
              )}
            </button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-8 sm:py-8">
          <div key={location.pathname} className="animate-page-enter">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}

import { Moon, RefreshCw, ShieldCheck, Sun } from 'lucide-react';
import type { BackendHealthState } from '../hooks/useBackendHealth';
import type { ThemeMode } from '../hooks/useTheme';
import { getApiBaseUrl } from '../services/apiClient';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '../components/ui/Card';

interface SettingsPageProps {
  theme: ThemeMode;
  onSetTheme: (theme: ThemeMode) => void;
  healthState: BackendHealthState;
  onRefreshHealth: () => void;
}

export function SettingsPage({
  theme,
  onSetTheme,
  healthState,
  onRefreshHealth,
}: SettingsPageProps) {
  const { health, status, errorMessage, latencyMs } = healthState;

  return (
    <div className="space-y-6 animate-fade-up">
      {/* Appearance */}
      <Card>
        <CardHeader>
          <div>
            <CardTitle>Interface Appearance</CardTitle>
            <CardDescription>
              Switch between dark obsidian and crisp daylight themes. Preference is persisted locally in your browser.
            </CardDescription>
          </div>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <button
            type="button"
            onClick={() => onSetTheme('dark')}
            className={`flex items-center gap-3 rounded-xl border p-4 text-left transition-all cursor-pointer ${
              theme === 'dark'
                ? 'border-red-500 bg-red-50/70 ring-1 ring-red-500/30 dark:border-rose-500/70 dark:bg-red-500/10'
                : 'border-zinc-200 hover:bg-zinc-50 dark:border-zinc-800 dark:hover:bg-zinc-900'
            }`}
          >
            <Moon className="h-5 w-5 text-rose-500" />
            <div>
              <p className="text-sm font-semibold text-zinc-950 dark:text-zinc-100">
                Obsidian Dark Theme
              </p>
              <p className="text-xs text-zinc-500 dark:text-zinc-400">
                High-contrast dark canvas with crimson gradient accents.
              </p>
            </div>
          </button>

          <button
            type="button"
            onClick={() => onSetTheme('light')}
            className={`flex items-center gap-3 rounded-xl border p-4 text-left transition-all cursor-pointer ${
              theme === 'light'
                ? 'border-red-500 bg-red-50/70 ring-1 ring-red-500/30 dark:bg-red-500/10'
                : 'border-zinc-200 hover:bg-zinc-50 dark:border-zinc-800 dark:hover:bg-zinc-900'
            }`}
          >
            <Sun className="h-5 w-5 text-amber-500" />
            <div>
              <p className="text-sm font-semibold text-zinc-950 dark:text-zinc-100">
                Light Theme
              </p>
              <p className="text-xs text-zinc-500 dark:text-zinc-400">
                Clean daylight surface for spreadsheet auditing.
              </p>
            </div>
          </button>
        </CardContent>
      </Card>

      {/* Backend & Security Diagnostics */}
      <Card>
        <CardHeader>
          <div>
            <CardTitle>Backend Connectivity &amp; Security Policy</CardTitle>
            <CardDescription>
              Live policy parameters retrieved from <code className="font-mono">{getApiBaseUrl()}/health</code>.
            </CardDescription>
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={onRefreshHealth}
            icon={<RefreshCw className="h-3.5 w-3.5" />}
          >
            Re-test Connection
          </Button>
        </CardHeader>
        <CardContent>
          <dl className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <div className="rounded-xl border border-zinc-200/80 p-4 dark:border-zinc-800">
              <dt className="text-xs text-zinc-500 dark:text-zinc-400">API Status</dt>
              <dd className="mt-1.5 flex items-center gap-2 text-sm font-semibold">
                {status === 'connected' ? (
                  <Badge tone="emerald">Connected ({latencyMs ?? 0} ms)</Badge>
                ) : status === 'loading' ? (
                  <Badge tone="amber">Checking...</Badge>
                ) : (
                  <Badge tone="rose">Error: {errorMessage}</Badge>
                )}
              </dd>
            </div>

            <div className="rounded-xl border border-zinc-200/80 p-4 dark:border-zinc-800">
              <dt className="text-xs text-zinc-500 dark:text-zinc-400">SQLite Database</dt>
              <dd className="mt-1.5 font-mono text-sm font-medium text-zinc-900 dark:text-zinc-100">
                {health ? `${health.database.engine} (${health.database.status})` : '—'}
              </dd>
            </div>

            <div className="rounded-xl border border-zinc-200/80 p-4 dark:border-zinc-800">
              <dt className="text-xs text-zinc-500 dark:text-zinc-400">Max Upload Limit</dt>
              <dd className="mt-1.5 font-mono text-sm font-medium text-zinc-900 dark:text-zinc-100">
                {health ? `${health.upload_policy.max_upload_size_mb} MB` : '—'}
              </dd>
            </div>

            <div className="rounded-xl border border-zinc-200/80 p-4 dark:border-zinc-800">
              <dt className="text-xs text-zinc-500 dark:text-zinc-400">Allowed Workbook Types</dt>
              <dd className="mt-1.5 font-mono text-sm font-medium text-zinc-900 dark:text-zinc-100">
                {health ? health.upload_policy.allowed_extensions.join(', ') : '—'}
              </dd>
            </div>

            <div className="rounded-xl border border-zinc-200/80 p-4 dark:border-zinc-800 sm:col-span-2">
              <dt className="text-xs text-zinc-500 dark:text-zinc-400">Data Privacy Guarantees</dt>
              <dd className="mt-1.5 flex items-center gap-2 text-xs font-medium text-zinc-700 dark:text-zinc-300">
                <ShieldCheck className="h-4 w-4 shrink-0 text-red-500" />
                <span>
                  Original uploaded Excel files are never modified, never exposed via public URLs, and ephemeral workspaces auto-clean.
                </span>
              </dd>
            </div>
          </dl>
        </CardContent>
      </Card>
    </div>
  );
}

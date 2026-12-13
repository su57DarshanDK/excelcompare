import { Database, Lock, RefreshCw, Server, ShieldCheck } from 'lucide-react';
import type { BackendHealthState } from '../hooks/useBackendHealth';
import { formatUtcTimestamp } from '../utils/formatters';
import { Badge } from './ui/Badge';
import { Button } from './ui/Button';
import { Card, CardContent } from './ui/Card';

interface BackendStatusBannerProps {
  healthState: BackendHealthState;
  onRefresh: () => void;
}

export function BackendStatusBanner({
  healthState,
  onRefresh,
}: BackendStatusBannerProps) {
  const { status, health, latencyMs, errorMessage, lastCheckedAt } = healthState;

  return (
    <Card className="overflow-hidden">
      <CardContent className="flex flex-col gap-4 py-4 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex items-start gap-3.5">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-zinc-100 text-zinc-700 dark:bg-zinc-800 dark:text-zinc-200">
            <Server className="h-5 w-5" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="font-display text-sm font-semibold text-zinc-950 dark:text-zinc-100">
                FastAPI &amp; SQLite Engine Connectivity
              </h2>
              {status === 'connected' && health && (
                <Badge tone="crimson">
                  {health.status.toUpperCase()} · v{health.version}
                </Badge>
              )}
              {status === 'loading' && <Badge tone="amber">Connecting...</Badge>}
              {status === 'error' && <Badge tone="rose">Offline</Badge>}
            </div>
            <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
              {status === 'connected' && health ? (
                <>
                  {health.phase} · Environment{' '}
                  <span className="font-mono text-zinc-700 dark:text-zinc-300">
                    {health.environment}
                  </span>{' '}
                  · Last verified {formatUtcTimestamp(lastCheckedAt)}
                </>
              ) : status === 'error' ? (
                <span className="text-red-600 dark:text-rose-400">
                  {errorMessage} — Start the FastAPI server on port 8000 and retry.
                </span>
              ) : (
                'Polling GET /api/health endpoint...'
              )}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {health && (
            <div className="flex flex-wrap items-center gap-2 text-xs text-zinc-600 dark:text-zinc-300">
              <span className="inline-flex items-center gap-1.5 rounded-lg bg-zinc-100 px-2.5 py-1.5 dark:bg-zinc-800/80">
                <Database className="h-3.5 w-3.5 text-emerald-500" />
                SQLite: {health.database.status}
              </span>
              <span className="inline-flex items-center gap-1.5 rounded-lg bg-zinc-100 px-2.5 py-1.5 dark:bg-zinc-800/80">
                <ShieldCheck className="h-3.5 w-3.5 text-red-500" />
                Max {health.upload_policy.max_upload_size_mb} MB (
                {health.upload_policy.allowed_extensions.join(', ')})
              </span>
              <span className="inline-flex items-center gap-1.5 rounded-lg bg-zinc-100 px-2.5 py-1.5 dark:bg-zinc-800/80">
                <Lock className="h-3.5 w-3.5 text-amber-500" />
                Read-Only Source Guarantee
              </span>
              {latencyMs !== null && (
                <span className="font-mono text-[11px] text-zinc-400">
                  {latencyMs}ms
                </span>
              )}
            </div>
          )}

          <Button
            variant="outline"
            size="sm"
            onClick={onRefresh}
            icon={<RefreshCw className="h-3.5 w-3.5" />}
          >
            Verify Health
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}

import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, FileSpreadsheet, GitCompareArrows, History, ShieldCheck } from 'lucide-react';
import { Button } from '../components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../components/ui/Card';
import { getComparisonHistory } from '../services/workspaceService';
import type { ComparisonHistoryItem } from '../types/api';
import { formatUtcTimestamp } from '../utils/formatters';

export function DashboardPage() {
  const [latest, setLatest] = useState<ComparisonHistoryItem | null>(null);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    let cancelled = false;
    getComparisonHistory(1)
      .then((res) => {
        if (!cancelled) setLatest(res.items[0] ?? null);
      })
      .catch(() => {
        if (!cancelled) setLatest(null);
      })
      .finally(() => {
        if (!cancelled) setLoaded(true);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <div className="space-y-6 animate-fade-up">
      <Card interactive>
        <CardHeader>
          <div>
            <CardTitle>Master-to-Secondary Excel Comparison</CardTitle>
            <CardDescription>
              Identify every record in File A (Main / Master) that is missing from File B (Secondary), with sequential SL No. and original File A Row No.
            </CardDescription>
          </div>
          <Link to="/compare">
            <Button size="md" icon={<GitCompareArrows className="h-4 w-4" />}>
              Compare Files
            </Button>
          </Link>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-4 text-xs sm:grid-cols-3">
          <div className="rounded-xl border border-zinc-200/80 bg-zinc-50/70 p-4 dark:border-zinc-800 dark:bg-zinc-950/60">
            <p className="font-semibold text-zinc-950 dark:text-zinc-100">
              1. One-Way Matching
            </p>
            <p className="mt-1 text-zinc-600 dark:text-zinc-400">
              Checks every record from File A against File B automatically while preserving leading zeros.
            </p>
          </div>
          <div className="rounded-xl border border-zinc-200/80 bg-zinc-50/70 p-4 dark:border-zinc-800 dark:bg-zinc-950/60">
            <p className="font-semibold text-zinc-950 dark:text-zinc-100">
              2. Dual Numbering
            </p>
            <p className="mt-1 text-zinc-600 dark:text-zinc-400">
              Displays both <strong>SL No.</strong> (1, 2, 3...) and immutable <strong>File A Row No.</strong> in tables and exports.
            </p>
          </div>
          <div className="rounded-xl border border-zinc-200/80 bg-zinc-50/70 p-4 dark:border-zinc-800 dark:bg-zinc-950/60">
            <div className="flex items-center gap-1.5 font-semibold text-zinc-950 dark:text-zinc-100">
              <ShieldCheck className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
              <span>3. Read-Only Safety</span>
            </div>
            <p className="mt-1 text-zinc-600 dark:text-zinc-400">
              Source Excel workbooks are never modified; row deletions with Undo affect only report results.
            </p>
          </div>
        </CardContent>
      </Card>

      <Card interactive>
        <CardHeader>
          <div className="flex items-center gap-2">
            <History className="h-4 w-4 text-red-500" />
            <div>
              <CardTitle>Most Recent Comparison</CardTitle>
              <CardDescription>
                Latest comparison recorded in local SQLite history.
              </CardDescription>
            </div>
          </div>
          <Link to="/history">
            <Button variant="outline" size="sm">
              View All History
              <ArrowRight className="ml-1.5 h-3.5 w-3.5" />
            </Button>
          </Link>
        </CardHeader>
        <CardContent>
          {!loaded ? (
            <p className="text-xs text-zinc-500">Loading recent history...</p>
          ) : !latest ? (
            <div className="flex flex-col items-center justify-center py-8 text-center">
              <FileSpreadsheet className="h-8 w-8 text-zinc-400" />
              <p className="mt-2 text-sm font-medium text-zinc-800 dark:text-zinc-200">
                No comparisons run yet
              </p>
              <p className="mt-1 text-xs text-zinc-500">
                Open Compare Files to upload File A and File B.
              </p>
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-4 text-xs sm:grid-cols-4">
              <div>
                <p className="text-zinc-500">Date &amp; Time</p>
                <p className="mt-1 font-mono font-medium text-zinc-900 dark:text-zinc-100">
                  {formatUtcTimestamp(latest.compared_at)}
                </p>
              </div>
              <div>
                <p className="text-zinc-500">File A (Master)</p>
                <p className="mt-1 truncate font-semibold text-zinc-900 dark:text-zinc-100">
                  {latest.file_a_filename}
                </p>
              </div>
              <div>
                <p className="text-zinc-500">File B (Secondary)</p>
                <p className="mt-1 truncate font-semibold text-zinc-900 dark:text-zinc-100">
                  {latest.file_b_filename}
                </p>
              </div>
              <div>
                <p className="text-zinc-500">Missing Records</p>
                <p className="mt-1 font-mono text-base font-bold text-red-600 dark:text-rose-400">
                  {latest.missing_records_count.toLocaleString()}
                </p>
              </div>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

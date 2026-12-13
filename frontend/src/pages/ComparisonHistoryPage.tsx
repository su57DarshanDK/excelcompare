import { useNavigate } from 'react-router-dom';
import { GitCompareArrows, History } from 'lucide-react';
import { Button } from '../components/ui/Button';
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '../components/ui/Card';
import { EmptyState } from '../components/ui/EmptyState';

export function ComparisonHistoryPage() {
  const navigate = useNavigate();

  return (
    <Card className="animate-fade-up">
      <CardHeader>
        <div>
          <CardTitle>Audit &amp; Comparison Run History</CardTitle>
          <CardDescription>
            Metadata records from SQLite (<code className="font-mono">comparison_jobs</code>). Original uploaded files are never stored publicly.
          </CardDescription>
        </div>
      </CardHeader>
      <CardContent className="space-y-6">
        <div className="overflow-x-auto rounded-xl border border-zinc-200/80 dark:border-zinc-800">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-zinc-200/80 bg-zinc-50 text-[11px] font-semibold uppercase tracking-wider text-zinc-500 dark:border-zinc-800 dark:bg-zinc-950/60 dark:text-zinc-400">
                <th className="px-4 py-3">Job Title</th>
                <th className="px-4 py-3">Baseline (File A)</th>
                <th className="px-4 py-3">Target (File B)</th>
                <th className="px-4 py-3">Identifier Mode</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Created</th>
              </tr>
            </thead>
          </table>
          <div className="p-6">
            <EmptyState
              icon={<History className="h-6 w-6" />}
              title="No comparison history yet"
              description="Once you execute your first workbook comparison, job metadata, SHA-256 fingerprints, and discrepancy counts will appear here."
              action={
                <Button
                  onClick={() => navigate('/compare/new')}
                  icon={<GitCompareArrows className="h-4 w-4" />}
                >
                  Open New Comparison
                </Button>
              }
            />
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

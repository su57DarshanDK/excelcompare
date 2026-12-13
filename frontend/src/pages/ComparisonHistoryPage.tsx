import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { GitCompareArrows, History, Loader2 } from 'lucide-react';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../components/ui/Card';
import { getComparisonHistory } from '../services/workspaceService';
import type { ComparisonHistoryItem } from '../types/api';
import { formatUtcTimestamp } from '../utils/formatters';

export function ComparisonHistoryPage() {
  const [items, setItems] = useState<ComparisonHistoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    getComparisonHistory(50)
      .then((res) => {
        if (!cancelled) setItems(res.items);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof Error ? err.message : 'Unable to load comparison history.'
          );
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <div className="space-y-6 animate-fade-up">
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <History className="h-4 w-4 text-[#60796A] dark:text-[#A8BBAE]" />
            <div>
              <CardTitle>Comparison History</CardTitle>
              <CardDescription>
                Completed comparisons showing date, File A (Master), File B (Secondary), and missing record count.
              </CardDescription>
            </div>
          </div>
          <Link to="/compare">
            <Button size="sm" icon={<GitCompareArrows className="h-3.5 w-3.5" />}>
              New Comparison
            </Button>
          </Link>
        </CardHeader>
        <CardContent>
          {loading ? (
            <div className="flex items-center gap-2 py-8 text-xs text-[#5E676E] dark:text-[#B4BDC3]">
              <Loader2 className="h-4 w-4 animate-spin text-[#60796A] dark:text-[#A8BBAE]" />
              Loading comparison history...
            </div>
          ) : error ? (
            <p className="py-6 text-xs font-semibold text-[#171B1D] dark:text-[#F0EEE8]">{error}</p>
          ) : items.length === 0 ? (
            <div className="py-10 text-center text-xs text-[#5E676E] dark:text-[#B4BDC3]">
              No comparisons recorded yet. Compare File A and File B to see history here.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-[#D9DDE0] bg-[#FAF9F5] text-[11px] font-semibold uppercase tracking-wider text-[#5E676E] dark:border-[#D9DDE0]/20 dark:bg-[#1E2326]/85 dark:text-[#B4BDC3]">
                    <th className="px-4 py-3">Date &amp; Time</th>
                    <th className="px-4 py-3">File A Filename</th>
                    <th className="px-4 py-3">File B Filename</th>
                    <th className="px-4 py-3 text-right">Missing Records</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#D9DDE0]/70 dark:divide-[#D9DDE0]/14">
                  {items.map((item) => (
                    <tr
                      key={item.comparison_id}
                      className="transition-colors hover:bg-[#E6ECE7]/45 dark:hover:bg-[#60796A]/14"
                    >
                      <td className="whitespace-nowrap px-4 py-3 font-mono text-[#5E676E] dark:text-[#D9DDE0]">
                        {formatUtcTimestamp(item.compared_at)}
                      </td>
                      <td className="px-4 py-3 font-medium text-[#171B1D] dark:text-[#F0EEE8]">
                        {item.file_a_filename}
                      </td>
                      <td className="px-4 py-3 text-[#303638] dark:text-[#D9DDE0]">
                        {item.file_b_filename}
                      </td>
                      <td className="px-4 py-3 text-right">
                        <Badge tone="sage" className="font-mono">
                          {item.missing_records_count.toLocaleString()} missing
                        </Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

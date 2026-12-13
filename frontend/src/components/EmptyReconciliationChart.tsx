import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { BarChart3 } from 'lucide-react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from './ui/Card';

const ZERO_STATE_CATEGORIES = [
  { category: 'Matched', count: 0 },
  { category: 'Changed', count: 0 },
  { category: 'Missing', count: 0 },
  { category: 'New', count: 0 },
  { category: 'Duplicate IDs', count: 0 },
  { category: 'Invalid IDs', count: 0 },
];

export function EmptyReconciliationChart() {
  return (
    <Card className="relative overflow-hidden">
      <CardHeader>
        <div>
          <CardTitle>Reconciliation Outcome Distribution</CardTitle>
          <CardDescription>
            Live period-over-period breakdown populates automatically after your first workbook comparison.
          </CardDescription>
        </div>
      </CardHeader>
      <CardContent className="relative">
        <div className="h-64 w-full opacity-35">
          <ResponsiveContainer width="100%" height={256} minWidth={0}>
            <BarChart
              data={ZERO_STATE_CATEGORIES}
              margin={{ top: 12, right: 16, left: -16, bottom: 4 }}
            >
              <CartesianGrid strokeDasharray="3 3" stroke="#71717a" strokeOpacity={0.28} />
              <XAxis
                dataKey="category"
                tick={{ fontSize: 12, fill: '#71717a' }}
                axisLine={false}
                tickLine={false}
              />
              <YAxis
                domain={[0, 10]}
                tick={{ fontSize: 12, fill: '#71717a' }}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip />
              <Bar dataKey="count" fill="#ef4444" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="absolute inset-0 flex flex-col items-center justify-center bg-white/60 px-6 text-center backdrop-blur-[1px] dark:bg-zinc-900/60">
          <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-xl bg-zinc-100 text-red-600 dark:bg-zinc-800 dark:text-rose-400">
            <BarChart3 className="h-5 w-5" />
          </div>
          <p className="font-display text-sm font-semibold text-zinc-950 dark:text-zinc-100">
            No comparison telemetry recorded yet
          </p>
          <p className="mt-1 max-w-sm text-xs text-zinc-500 dark:text-zinc-400">
            No synthetic or placeholder numbers are displayed. Stage File A and File B in Phase 2 to populate audit analytics.
          </p>
        </div>
      </CardContent>
    </Card>
  );
}

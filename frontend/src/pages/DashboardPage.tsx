import { useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  CopyCheck,
  FileDiff,
  FilePlus2,
  FileSpreadsheet,
  FileX2,
  GitCompareArrows,
  KeyRound,
  Layers,
} from 'lucide-react';
import { BackendStatusBanner } from '../components/BackendStatusBanner';
import { EmptyReconciliationChart } from '../components/EmptyReconciliationChart';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '../components/ui/Card';
import { EmptyState } from '../components/ui/EmptyState';
import { TiltSurface } from '../components/ui/TiltSurface';
import type { BackendHealthState } from '../hooks/useBackendHealth';

interface DashboardPageProps {
  healthState: BackendHealthState;
  onRefreshHealth: () => void;
}

const KPI_CARDS = [
  {
    label: 'Comparisons Executed',
    value: '0',
    caption: 'Awaiting first comparison job',
    icon: GitCompareArrows,
  },
  {
    label: 'Matched Records',
    value: '—',
    caption: 'Populates after File A / B run',
    icon: CheckCircle2,
  },
  {
    label: 'Changed Field Values',
    value: '—',
    caption: 'Previous vs current diffs',
    icon: FileDiff,
  },
  {
    label: 'Missing / New Records',
    value: '—',
    caption: 'Period delta exceptions',
    icon: AlertTriangle,
  },
];

const DETECTION_CAPABILITIES = [
  {
    category: 'Missing from Second Workbook',
    description:
      'Present in baseline (November / File A) but absent in target (December / File B).',
    icon: FileX2,
    badge: 'Delta',
  },
  {
    category: 'Newly Appearing in Second Workbook',
    description: 'Absent in baseline period but newly added in target period.',
    icon: FilePlus2,
    badge: 'Delta',
  },
  {
    category: 'Available in Both Workbooks',
    description: 'Identifier resolved in both workbooks; eligible for field-level comparison.',
    icon: CheckCircle2,
    badge: 'Core',
  },
  {
    category: 'Changed Field Values',
    description: 'Matched record where selected fields changed (never misclassified as missing).',
    icon: FileDiff,
    badge: 'Field Diff',
  },
  {
    category: 'Duplicate Identifiers',
    description: 'Flags non-unique single or composite keys within either workbook.',
    icon: CopyCheck,
    badge: 'Audit',
  },
  {
    category: 'Blank or Invalid Identifiers',
    description: 'Isolates rows with empty, null, or malformed key identifiers.',
    icon: AlertTriangle,
    badge: 'Audit',
  },
];

export function DashboardPage({
  healthState,
  onRefreshHealth,
}: DashboardPageProps) {
  const navigate = useNavigate();

  return (
    <div className="space-y-6 animate-fade-up">
      {/* Compact Layered Workspace Hero Header */}
      <div className="relative overflow-hidden rounded-2xl border border-zinc-200/90 bg-white px-6 py-5 surface-elevated dark:border-zinc-800/90 dark:bg-[#0e1015]">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -top-24 -right-24 h-64 w-64 rounded-full bg-red-500/8 blur-3xl dark:bg-red-600/14"
        />
        <div className="relative z-10 flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <p className="font-mono text-[11px] font-semibold uppercase tracking-widest text-red-600 dark:text-rose-400">
              Reconciliation Workspace
            </p>
            <h2 className="mt-1 font-display text-2xl font-bold tracking-tight text-zinc-950 dark:text-white">
              Compare Smarter.{' '}
              <span className="bg-gradient-to-r from-red-500 via-rose-500 to-red-600 bg-clip-text text-transparent">
                Find What&apos;s Missing.
              </span>
            </h2>
          </div>
          <Button
            onClick={() => navigate('/compare/new')}
            icon={<GitCompareArrows className="h-4 w-4" />}
          >
            Stage File A &amp; File B
          </Button>
        </div>
      </div>

      {/* Live Backend & SQLite Status */}
      <BackendStatusBanner
        healthState={healthState}
        onRefresh={onRefreshHealth}
      />

      {/* 3D Tilt KPI Cards */}
      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {KPI_CARDS.map((card) => {
          const Icon = card.icon;
          return (
            <TiltSurface key={card.label} maxTiltDeg={6} liftPx={4}>
              <Card className="h-full surface-elevated-hover hover:border-red-500/35 dark:hover:border-red-500/40">
                <CardContent className="flex items-start justify-between">
                  <div>
                    <p className="text-xs font-medium text-zinc-500 dark:text-zinc-400">
                      {card.label}
                    </p>
                    <p className="mt-2 font-mono text-2xl font-semibold tracking-tight text-zinc-950 dark:text-white">
                      {card.value}
                    </p>
                    <p className="mt-1 text-xs text-zinc-400 dark:text-zinc-500">
                      {card.caption}
                    </p>
                  </div>
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-red-100 bg-red-50 text-red-600 shadow-2xs transition-transform duration-200 group-hover/tilt:scale-105 dark:border-red-500/20 dark:bg-red-500/12 dark:text-rose-400">
                    <Icon className="h-4 w-4" />
                  </div>
                </CardContent>
              </Card>
            </TiltSurface>
          );
        })}
      </section>

      {/* Primary Empty State & Chart Scaffold */}
      <section className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="lg:col-span-6">
          <Card interactive className="h-full">
            <CardHeader>
              <div>
                <CardTitle>Ready for Period Comparison</CardTitle>
                <CardDescription>
                  Phase 1 foundation active — stage workbooks without altering source files.
                </CardDescription>
              </div>
              <Badge tone="crimson">Phase 1 Ready</Badge>
            </CardHeader>
            <CardContent>
              <EmptyState
                icon={<FileSpreadsheet className="h-6 w-6" />}
                title="No workbook comparisons yet"
                description="Stage November / File A and December / File B to identify missing records, new additions, duplicate/invalid keys, and field-level value changes."
                action={
                  <>
                    <Button
                      onClick={() => navigate('/compare/new')}
                      icon={<GitCompareArrows className="h-4 w-4" />}
                    >
                      Open Upload Workspace
                    </Button>
                    <Button
                      variant="outline"
                      onClick={() => navigate('/settings')}
                      icon={<ArrowRight className="h-4 w-4" />}
                    >
                      Inspect Security Policy
                    </Button>
                  </>
                }
                secondaryMeta="Supported formats: .xlsx, .xls · Original files are never modified"
              />
            </CardContent>
          </Card>
        </div>

        <div className="lg:col-span-6">
          <EmptyReconciliationChart />
        </div>
      </section>

      {/* Comparison Architecture Overview */}
      <section className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-8">
          <CardHeader>
            <div>
              <CardTitle>Reconciliation Detection Matrix</CardTitle>
              <CardDescription>
                Six audit classifications supported by the EXCELCOMPARE architecture.
              </CardDescription>
            </div>
          </CardHeader>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-zinc-100 bg-zinc-50/90 text-xs font-semibold uppercase tracking-wider text-zinc-500 dark:border-zinc-800 dark:bg-zinc-950/60 dark:text-zinc-400">
                  <th className="px-6 py-3">Audit Outcome</th>
                  <th className="px-6 py-3">Type</th>
                  <th className="px-6 py-3">Behavior</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800/80">
                {DETECTION_CAPABILITIES.map((item) => {
                  const Icon = item.icon;
                  return (
                    <tr
                      key={item.category}
                      className="transition-colors hover:bg-zinc-50/80 dark:hover:bg-zinc-800/35"
                    >
                      <td className="px-6 py-3.5 font-medium text-zinc-900 dark:text-zinc-100">
                        <div className="flex items-center gap-2.5">
                          <Icon className="h-4 w-4 shrink-0 text-red-500" />
                          <span>{item.category}</span>
                        </div>
                      </td>
                      <td className="px-6 py-3.5">
                        <Badge tone="neutral">{item.badge}</Badge>
                      </td>
                      <td className="px-6 py-3.5 text-xs text-zinc-500 dark:text-zinc-400">
                        {item.description}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </Card>

        <Card interactive className="lg:col-span-4">
          <CardHeader>
            <div>
              <CardTitle>Identification Architecture</CardTitle>
              <CardDescription>
                Flexible key matching &amp; column header mapping.
              </CardDescription>
            </div>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="rounded-xl border border-zinc-200/80 bg-zinc-50/90 p-4 dark:border-zinc-800 dark:bg-zinc-950/60">
              <div className="flex items-center gap-2 text-xs font-semibold text-zinc-900 dark:text-zinc-100">
                <KeyRound className="h-4 w-4 text-red-500" />
                <span>Single &amp; Composite Keys</span>
              </div>
              <p className="mt-1.5 text-xs leading-relaxed text-zinc-500 dark:text-zinc-400">
                Match records using one unique column (e.g., <code className="text-zinc-700 dark:text-zinc-300">RC Number</code>) or a multi-column composite key across sheets.
              </p>
            </div>

            <div className="rounded-xl border border-zinc-200/80 bg-zinc-50/90 p-4 dark:border-zinc-800 dark:bg-zinc-950/60">
              <div className="flex items-center gap-2 text-xs font-semibold text-zinc-900 dark:text-zinc-100">
                <Layers className="h-4 w-4 text-rose-500" />
                <span>Differently Named Headers</span>
              </div>
              <p className="mt-1.5 text-xs leading-relaxed text-zinc-500 dark:text-zinc-400">
                Map mismatched column headers between periods (e.g., <code className="text-zinc-700 dark:text-zinc-300">Owner</code> &rarr; <code className="text-zinc-700 dark:text-zinc-300">Registered Owner</code>) while preserving field diff accuracy.
              </p>
            </div>
          </CardContent>
        </Card>
      </section>
    </div>
  );
}

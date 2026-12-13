import { Component, Suspense, lazy, useCallback, useEffect, useRef, useState } from 'react';
import type { ErrorInfo, PointerEvent as ReactPointerEvent, ReactNode } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  Clock,
  FileSpreadsheet,
  GitCompareArrows,
  History,
  Sparkles,
} from 'lucide-react';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '../components/ui/Card';
import { TiltSurface } from '../components/ui/TiltSurface';
import { getComparisonHistory } from '../services/workspaceService';
import type { ComparisonHistoryItem } from '../types/api';
import { formatUtcTimestamp } from '../utils/formatters';

const ACTIVE_SESSION_KEY = 'excelcompare.active_session.v2';

const LazyTubeCursorScene = lazy(() => import('../components/TubeCursorScene'));

class TubeErrorBoundary extends Component<
  { children: ReactNode },
  { hasError: boolean }
> {
  state = { hasError: false };

  static getDerivedStateFromError(): { hasError: boolean } {
    return { hasError: true };
  }

  componentDidCatch(_error: Error, _info: ErrorInfo) {
    // Graceful fallback to KineticGrid background alone if WebGL fails
  }

  render() {
    if (this.state.hasError) {
      return null;
    }
    return this.props.children;
  }
}

const HOW_IT_WORKS_STEPS = [
  {
    step: '01',
    title: 'Upload File A (Main / Master)',
    desc: 'Stage your reference workbook (.xlsx, .xls, or HTML-table .xls).',
  },
  {
    step: '02',
    title: 'Upload File B (Secondary)',
    desc: 'Stage the secondary workbook to check against your master file.',
  },
  {
    step: '03',
    title: 'Find Records Missing from File B',
    desc: 'Auto-match IDs with preserved leading zeros, SL No., and File A Row No.',
  },
  {
    step: '04',
    title: 'Download or Print Reports',
    desc: 'Trim unwanted rows/columns with Undo, then export Excel, PDF, or Print.',
  },
];

export function DashboardPage() {
  const navigate = useNavigate();
  const [historyItems, setHistoryItems] = useState<ComparisonHistoryItem[]>([]);
  const [loaded, setLoaded] = useState(false);
  const heroSpotlightRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    let cancelled = false;
    getComparisonHistory(5)
      .then((res) => {
        if (!cancelled) setHistoryItems(res.items);
      })
      .catch(() => {
        if (!cancelled) setHistoryItems([]);
      })
      .finally(() => {
        if (!cancelled) setLoaded(true);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const handleHeroPointerMove = useCallback((e: ReactPointerEvent<HTMLElement>) => {
    const spot = heroSpotlightRef.current;
    if (!spot) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;
    spot.style.opacity = '1';
    spot.style.background = `radial-gradient(420px circle at ${x}px ${y}px, rgba(168, 187, 174, 0.16), transparent 70%)`;
  }, []);

  const handleHeroPointerLeave = useCallback(() => {
    if (heroSpotlightRef.current) {
      heroSpotlightRef.current.style.opacity = '0';
    }
  }, []);

  const latest = historyItems[0] ?? null;

  const handleOpenRecentResults = (item: ComparisonHistoryItem) => {
    if (item.workspace_id) {
      sessionStorage.setItem(
        ACTIVE_SESSION_KEY,
        JSON.stringify({
          workspaceId: item.workspace_id,
          comparisonId: item.comparison_id,
        })
      );
      navigate('/compare');
      return;
    }
    navigate('/history');
  };

  return (
    <div className="space-y-6">
      {/* PHASE 2: FULL-WIDTH HERO SECTION (Brighter elevated surface over KineticGrid + 3D TubeCursor) */}
      <section
        onPointerMove={handleHeroPointerMove}
        onPointerLeave={handleHeroPointerLeave}
        className="animate-fade-up relative overflow-hidden rounded-3xl border border-[#D9DDE0] bg-[#FFFFFF]/96 px-6 py-9 backdrop-blur-md surface-elevated sm:px-10 sm:py-12 dark:border-[#D9DDE0]/28 dark:bg-gradient-to-br dark:from-[#363E42]/94 dark:via-[#2E3539]/92 dark:to-[#282E32]/94"
      >
        {/* Subtle Champagne luxury top-edge hairline */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-x-10 top-0 z-[2] h-px bg-gradient-to-r from-transparent via-[#C6AD83]/70 to-transparent"
        />

        {/* Layer 2: 3D Three.js TubeCursor flowing behind hero typography */}
        <TubeErrorBoundary>
          <Suspense fallback={null}>
            <LazyTubeCursorScene className="absolute inset-0 z-0 opacity-85 dark:opacity-100" />
          </Suspense>
        </TubeErrorBoundary>

        {/* Soft contrast veil behind left-aligned headline so text stays crisp over 3D tubes */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-y-0 left-0 z-[1] w-full max-w-2xl bg-gradient-to-r from-[#FFFFFF]/88 via-[#FAF9F5]/52 to-transparent dark:from-[#262C30]/86 dark:via-[#2B3236]/48 to-transparent"
        />

        {/* Ambient Sage radial halo + cursor spotlight */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -top-24 -right-24 z-[1] h-72 w-72 rounded-full bg-[#A8BBAE]/18 blur-3xl dark:bg-[#A8BBAE]/16"
        />
        <div
          ref={heroSpotlightRef}
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 z-[1] opacity-0 transition-opacity duration-300"
        />

        <div className="relative z-10 flex flex-col justify-between gap-8 lg:flex-row lg:items-end">
          <div className="max-w-2xl space-y-5">
            <Badge tone="sage" className="w-fit">
              <Sparkles className="h-3 w-3 text-[#C6AD83]" />
              One-Way Master Reconciliation
            </Badge>

            <h1 className="font-display text-4xl leading-[1.06] font-extrabold tracking-tight text-[#171B1D] sm:text-5xl dark:text-[#F0EEE8]">
              Your Excel Data.
              <br />
              <span className="bg-gradient-to-r from-[#4E6457] via-[#60796A] to-[#7B9786] bg-clip-text text-transparent dark:from-[#E4ECE6] dark:via-[#B8CBBE] dark:to-[#8AA794]">
                Under Control.
              </span>
            </h1>

            <p className="max-w-xl text-sm leading-relaxed text-[#5E676E] sm:text-base dark:text-[#DCE1E4]">
              Compare your master and secondary workbooks. Find every missing record with precision.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Link to="/compare">
                <Button size="lg" icon={<GitCompareArrows className="h-4 w-4" />}>
                  Start Comparing
                </Button>
              </Link>
              <Link to="/history">
                <Button variant="secondary" size="lg" icon={<History className="h-4 w-4" />}>
                  View Comparison History
                </Button>
              </Link>
            </div>
          </div>

          {/* Subtle Precision Stats Strip */}
          <div className="grid grid-cols-2 gap-3 sm:w-auto sm:min-w-[280px]">
            <div className="rounded-2xl border border-[#D9DDE0] bg-[#FAF9F5]/95 px-4 py-3.5 dark:border-[#D9DDE0]/22 dark:bg-[#1E2326]/82">
              <p className="font-mono text-[10px] font-semibold tracking-wider text-[#5E676E] uppercase dark:text-[#B4BDC3]">
                Direction
              </p>
              <p className="mt-1 font-display text-sm font-bold text-[#171B1D] dark:text-[#F0EEE8]">
                File A &rarr; File B
              </p>
            </div>
            <div className="rounded-2xl border border-[#D9DDE0] bg-[#FAF9F5]/95 px-4 py-3.5 dark:border-[#C6AD83]/38 dark:bg-[#1E2326]/82">
              <p className="font-mono text-[10px] font-semibold tracking-wider text-[#5E676E] uppercase dark:text-[#B4BDC3]">
                Numbering
              </p>
              <p className="mt-1 font-display text-sm font-bold text-[#60796A] dark:text-[#B8CBBE]">
                SL No. + Row No.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* PHASE 3: BENTO DASHBOARD GRID */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-6 lg:grid-cols-12">
        {/* 1. QUICK COMPARISON CARD */}
        <div className="animate-fade-up-delay-1 md:col-span-3 lg:col-span-5">
          <TiltSurface maxTiltDeg={2.5} liftPx={3} className="h-full">
            <Card interactive className="flex h-full flex-col justify-between">
              <CardHeader>
                <div>
                  <CardTitle>Quick Comparison</CardTitle>
                  <CardDescription>
                    Stage master and secondary Excel workbooks in one step.
                  </CardDescription>
                </div>
                <Badge tone="champagne">Master &rarr; Sec</Badge>
              </CardHeader>

              <CardContent className="flex flex-1 flex-col justify-between gap-5 py-5">
                {/* Spreadsheet-inspired schematic */}
                <div className="space-y-2.5 rounded-xl border border-[#D9DDE0] bg-[#FAF9F5] p-3.5 text-xs dark:border-[#D9DDE0]/16 dark:bg-[#1E2326]/85">
                  <div className="flex items-center justify-between gap-2 rounded-lg border border-[#A8BBAE] bg-[#FFFFFF] px-3 py-2 dark:border-[#A8BBAE]/50 dark:bg-[#333A3E]/95">
                    <div className="flex items-center gap-2">
                      <FileSpreadsheet className="h-4 w-4 text-[#60796A] dark:text-[#B8CBBE]" />
                      <span className="font-semibold text-[#171B1D] dark:text-[#F0EEE8]">
                        File A: Main / Master
                      </span>
                    </div>
                    <span className="font-mono text-[10px] font-semibold text-[#60796A] dark:text-[#B8CBBE]">
                      REFERENCE
                    </span>
                  </div>

                  <div className="flex items-center justify-between gap-2 rounded-lg border border-[#D9DDE0] bg-[#FFFFFF]/85 px-3 py-2 dark:border-[#D9DDE0]/18 dark:bg-[#23282B]/90">
                    <div className="flex items-center gap-2">
                      <FileSpreadsheet className="h-4 w-4 text-[#5E676E] dark:text-[#B4BDC3]" />
                      <span className="font-medium text-[#303638] dark:text-[#E5E8EA]">
                        File B: Secondary
                      </span>
                    </div>
                    <span className="font-mono text-[10px] text-[#5E676E] dark:text-[#B4BDC3]">
                      LOOKUP
                    </span>
                  </div>
                </div>

                <Link to="/compare" className="w-full">
                  <Button className="w-full" icon={<GitCompareArrows className="h-4 w-4" />}>
                    Compare Files
                  </Button>
                </Link>
              </CardContent>
            </Card>
          </TiltSurface>
        </div>

        {/* 2. RECENT COMPARISON CARD */}
        <div className="animate-fade-up-delay-1 md:col-span-3 lg:col-span-7">
          <Card interactive className="flex h-full flex-col justify-between">
            <CardHeader>
              <div>
                <CardTitle>Recent Comparison</CardTitle>
                <CardDescription>
                  Latest completed File A vs File B reconciliation run.
                </CardDescription>
              </div>
              {latest && (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => handleOpenRecentResults(latest)}
                >
                  View Results
                  <ArrowRight className="ml-1.5 h-3.5 w-3.5" />
                </Button>
              )}
            </CardHeader>

            <CardContent className="flex flex-1 flex-col justify-center py-5">
              {!loaded ? (
                <p className="text-xs text-[#5E676E] dark:text-[#B4BDC3]">Loading recent comparison...</p>
              ) : !latest ? (
                <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-[#D9DDE0] bg-[#FAF9F5]/65 py-8 text-center dark:border-[#D9DDE0]/22 dark:bg-[#1E2326]/65">
                  <FileSpreadsheet className="h-8 w-8 text-[#5E676E] dark:text-[#B4BDC3]" />
                  <p className="mt-2.5 text-sm font-semibold text-[#171B1D] dark:text-[#F0EEE8]">
                    No comparisons recorded yet
                  </p>
                  <p className="mt-1 max-w-xs text-xs text-[#5E676E] dark:text-[#B4BDC3]">
                    Upload File A and File B in Compare Files to inspect missing records.
                  </p>
                </div>
              ) : (
                <div className="space-y-4">
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    <div className="rounded-xl border border-[#A8BBAE] bg-[#FAF9F5] p-3.5 dark:border-[#A8BBAE]/50 dark:bg-[#1E2326]/85">
                      <p className="font-mono text-[10px] font-semibold tracking-wider text-[#60796A] uppercase dark:text-[#B8CBBE]">
                        File A (Master)
                      </p>
                      <p
                        className="mt-1 truncate text-sm font-semibold text-[#171B1D] dark:text-[#F0EEE8]"
                        title={latest.file_a_filename}
                      >
                        {latest.file_a_filename}
                      </p>
                      <p className="mt-0.5 font-mono text-[11px] text-[#5E676E] dark:text-[#B4BDC3]">
                        {latest.total_file_a_records.toLocaleString()} records
                      </p>
                    </div>

                    <div className="rounded-xl border border-[#D9DDE0] bg-[#FAF9F5]/85 p-3.5 dark:border-[#D9DDE0]/18 dark:bg-[#1E2326]/70">
                      <p className="font-mono text-[10px] font-semibold tracking-wider text-[#5E676E] uppercase dark:text-[#B4BDC3]">
                        File B (Secondary)
                      </p>
                      <p
                        className="mt-1 truncate text-sm font-semibold text-[#171B1D] dark:text-[#F0EEE8]"
                        title={latest.file_b_filename}
                      >
                        {latest.file_b_filename}
                      </p>
                      <p className="mt-0.5 font-mono text-[11px] text-[#5E676E] dark:text-[#B4BDC3]">
                        {latest.total_file_b_records.toLocaleString()} records
                      </p>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#C6AD83]/65 bg-[#FAF8F3] px-4 py-3 dark:border-[#C6AD83]/42 dark:bg-[#1E2326]/90">
                    <div className="flex items-center gap-2 text-xs text-[#5E676E] dark:text-[#DCE1E4]">
                      <Clock className="h-3.5 w-3.5 text-[#C6AD83]" />
                      <span className="font-mono">
                        {formatUtcTimestamp(latest.compared_at)}
                      </span>
                    </div>

                    <div className="flex items-center gap-2">
                      <span className="text-xs font-medium text-[#5E676E] dark:text-[#B4BDC3]">
                        Missing from File B:
                      </span>
                      <span className="font-mono text-lg font-bold text-[#171B1D] dark:text-[#F0EEE8]">
                        {latest.missing_records_count.toLocaleString()}
                      </span>
                    </div>
                  </div>
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        {/* 3. HOW IT WORKS CARD */}
        <div className="animate-fade-up-delay-2 md:col-span-3 lg:col-span-5">
          <Card interactive className="h-full">
            <CardHeader>
              <div>
                <CardTitle>How It Works</CardTitle>
                <CardDescription>
                  Four clean steps from upload to audited report.
                </CardDescription>
              </div>
            </CardHeader>
            <CardContent className="space-y-3 py-5">
              {HOW_IT_WORKS_STEPS.map((item) => (
                <div
                  key={item.step}
                  className="flex items-start gap-3 rounded-xl border border-[#D9DDE0] bg-[#FAF9F5] px-3.5 py-2.5 dark:border-[#D9DDE0]/16 dark:bg-[#1E2326]/80"
                >
                  <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-lg border border-[#A8BBAE] bg-[#FFFFFF] font-mono text-[11px] font-bold text-[#60796A] dark:border-[#A8BBAE]/45 dark:bg-[#333A3E] dark:text-[#B8CBBE]">
                    {item.step}
                  </span>
                  <div className="min-w-0">
                    <p className="text-xs font-semibold text-[#171B1D] dark:text-[#F0EEE8]">
                      {item.title}
                    </p>
                    <p className="mt-0.5 text-[11px] leading-relaxed text-[#5E676E] dark:text-[#B4BDC3]">
                      {item.desc}
                    </p>
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>

        {/* 4. COMPARISON HISTORY PREVIEW CARD */}
        <div className="animate-fade-up-delay-2 md:col-span-3 lg:col-span-7">
          <Card interactive className="flex h-full flex-col justify-between">
            <CardHeader>
              <div className="flex items-center gap-2">
                <History className="h-4 w-4 text-[#60796A] dark:text-[#A8BBAE]" />
                <div>
                  <CardTitle>Comparison History</CardTitle>
                  <CardDescription>
                    Recent Master-to-Secondary reconciliation runs.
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

            <CardContent className="flex-1 py-4">
              {!loaded ? (
                <p className="py-6 text-xs text-[#5E676E] dark:text-[#B4BDC3]">Loading history...</p>
              ) : historyItems.length === 0 ? (
                <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-[#D9DDE0] bg-[#FAF9F5]/65 py-10 text-center dark:border-[#D9DDE0]/22 dark:bg-[#1E2326]/65">
                  <History className="h-7 w-7 text-[#5E676E] dark:text-[#B4BDC3]" />
                  <p className="mt-2 text-xs font-medium text-[#303638] dark:text-[#DCE1E4]">
                    Your recent comparisons will appear here automatically.
                  </p>
                </div>
              ) : (
                <div className="divide-y divide-[#D9DDE0]/75 dark:divide-[#D9DDE0]/14">
                  {historyItems.slice(0, 4).map((item) => (
                    <div
                      key={item.comparison_id}
                      className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-1 last:pb-1"
                    >
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-xs font-semibold text-[#171B1D] dark:text-[#F0EEE8]">
                          {item.file_a_filename}{' '}
                          <span className="font-normal text-[#89939A]">&rarr;</span>{' '}
                          <span className="font-normal text-[#303638] dark:text-[#DCE1E4]">
                            {item.file_b_filename}
                          </span>
                        </p>
                        <p className="mt-0.5 font-mono text-[11px] text-[#5E676E] dark:text-[#B4BDC3]">
                          {formatUtcTimestamp(item.compared_at)}
                        </p>
                      </div>

                      <Badge tone="sage" className="shrink-0 font-mono">
                        {item.missing_records_count.toLocaleString()} missing
                      </Badge>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}

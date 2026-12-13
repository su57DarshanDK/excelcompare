import { useCallback, useState } from 'react';
import type { PointerEvent as ReactPointerEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  CopyCheck,
  FileDiff,
  FilePlus2,
  FileSpreadsheet,
  FileX2,
  KeyRound,
  Layers,
  Lock,
  Moon,
  Printer,
  ShieldCheck,
  Sparkles,
  Sun,
} from 'lucide-react';
import { BrandMark } from '../assets/brandLogo';
import { FloatingSpreadsheetShowcase } from '../components/FloatingSpreadsheetShowcase';
import { ParticleCanvas } from '../components/ParticleCanvas';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { StatusPill } from '../components/ui/StatusPill';
import { TiltSurface } from '../components/ui/TiltSurface';
import type { BackendHealthState } from '../hooks/useBackendHealth';
import type { ThemeMode } from '../hooks/useTheme';

interface LandingPageProps {
  theme: ThemeMode;
  onToggleTheme: () => void;
  healthState: BackendHealthState;
  onRefreshHealth: () => void;
}

const CORE_CAPABILITIES = [
  {
    title: 'Missing & New Records',
    description:
      'Pinpoints records absent from the second period or newly introduced without manual VLOOKUP fragility.',
    icon: FileX2,
    tag: 'Period Delta',
  },
  {
    title: 'Field-Level Change Tracking',
    description:
      'Compares selected columns on matched records with exact Previous vs Current values—never misclassifying edits as missing.',
    icon: FileDiff,
    tag: 'Value Diff',
  },
  {
    title: 'Duplicate & Invalid Keys',
    description:
      'Surfaces colliding identifiers and blank or malformed keys before they corrupt financial or registry reconciliations.',
    icon: CopyCheck,
    tag: 'Data Hygiene',
  },
  {
    title: 'Single & Composite Keys',
    description:
      'Match by one primary column or combine multiple columns with explicit mapping across differently named headers.',
    icon: KeyRound,
    tag: 'Flexible Schema',
  },
  {
    title: 'Immutable Source Privacy',
    description:
      'Original .xlsx and .xls workbooks stay strictly read-only in isolated temporary workspaces that automatically purge.',
    icon: Lock,
    tag: 'Zero Exposure',
  },
  {
    title: 'Audit-Ready Exports',
    description:
      'Engineered for styled OpenPyXL workbooks, ReportLab PDFs, and high-contrast browser print-ready audit views.',
    icon: Printer,
    tag: 'Reporting',
  },
];

export function LandingPage({
  theme,
  onToggleTheme,
  healthState,
  onRefreshHealth,
}: LandingPageProps) {
  const navigate = useNavigate();
  const [heroPointer, setHeroPointer] = useState({ x: 0, y: 0 });

  const handleHeroPointerMove = useCallback(
    (event: ReactPointerEvent<HTMLElement>) => {
      const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches;
      const fine = window.matchMedia?.('(hover: hover) and (pointer: fine)')?.matches ?? true;
      if (reduced || !fine) return;

      const rect = event.currentTarget.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) return;
      const x = ((event.clientX - rect.left) / rect.width - 0.5) * 2;
      const y = ((event.clientY - rect.top) / rect.height - 0.5) * 2;
      setHeroPointer({ x, y });
    },
    []
  );

  const handleHeroPointerLeave = useCallback(() => {
    setHeroPointer({ x: 0, y: 0 });
  }, []);

  const scrollToFeatures = () => {
    const el = document.getElementById('features');
    el?.scrollIntoView({ behavior: 'smooth' });
  };

  return (
    <div className="min-h-screen bg-[#f6f7f9] text-zinc-950 dark:bg-[#060608] dark:text-zinc-50">
      {/* Minimalist Top Bar */}
      <header className="sticky top-0 z-40 border-b border-zinc-200/80 bg-white/80 backdrop-blur-md dark:border-zinc-800/80 dark:bg-[#060608]/80">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-8">
          <div className="flex items-center gap-3">
            <BrandMark className="h-8 w-8" />
            <span className="font-display text-sm font-bold tracking-tight text-zinc-950 dark:text-white">
              EXCELCOMPARE
            </span>
          </div>

          <nav
            className="hidden items-center gap-8 text-xs font-medium text-zinc-600 md:flex dark:text-zinc-400"
            aria-label="Landing Navigation"
          >
            <a
              href="#features"
              className="transition-colors hover:text-zinc-950 dark:hover:text-white"
            >
              Features
            </a>
            <a
              href="#architecture"
              className="transition-colors hover:text-zinc-950 dark:hover:text-white"
            >
              Architecture
            </a>
            <a
              href="#security"
              className="transition-colors hover:text-zinc-950 dark:hover:text-white"
            >
              Security
            </a>
          </nav>

          <div className="flex items-center gap-2.5">
            <div className="hidden sm:block">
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
              className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-zinc-200 bg-white/90 text-zinc-600 shadow-2xs transition-all hover:bg-zinc-100 hover:text-zinc-950 dark:border-zinc-800 dark:bg-zinc-900/90 dark:text-zinc-300 dark:hover:bg-zinc-800 dark:hover:text-white cursor-pointer"
            >
              {theme === 'dark' ? (
                <Sun className="h-4 w-4" />
              ) : (
                <Moon className="h-4 w-4" />
              )}
            </button>

            <Button
              size="sm"
              onClick={() => navigate('/dashboard')}
              icon={<ArrowRight className="h-3.5 w-3.5" />}
            >
              Workspace
            </Button>
          </div>
        </div>
      </header>

      {/* Interactive 3D Particle & Floating Spreadsheet Hero */}
      <section
        onPointerMove={handleHeroPointerMove}
        onPointerLeave={handleHeroPointerLeave}
        className="relative flex min-h-[calc(100vh-4rem)] flex-col items-center justify-center overflow-hidden px-4 py-16 sm:px-8 sm:py-20"
      >
        <ParticleCanvas theme={theme} variant="hero" />

        {/* Subtle 3D volumetric depth frame behind headline */}
        <div
          aria-hidden="true"
          style={{
            transform: `translate3d(${(heroPointer.x * -12).toFixed(1)}px, ${(heroPointer.y * -8).toFixed(1)}px, 0)`,
          }}
          className="pointer-events-none absolute top-1/3 left-1/2 h-[420px] w-[720px] -translate-x-1/2 -translate-y-1/2 rounded-full bg-red-500/8 blur-[120px] transition-transform duration-300 ease-out dark:bg-red-600/14"
        />

        <div className="relative z-10 mx-auto w-full max-w-6xl text-center">
          <div className="animate-fade-up mb-7 inline-flex items-center gap-2 rounded-full border border-zinc-200/90 bg-white/90 px-4 py-1.5 text-xs font-medium text-zinc-700 surface-elevated backdrop-blur-sm dark:border-zinc-800 dark:bg-zinc-900/80 dark:text-zinc-300">
            <Sparkles className="h-3.5 w-3.5 text-red-500" />
            <span>Period-Over-Period Excel Reconciliation Platform</span>
          </div>

          <h1 className="animate-fade-up-delay-1 font-display text-4xl font-bold tracking-tight text-zinc-950 sm:text-6xl lg:text-7xl lg:leading-[1.06] dark:text-white">
            <span className="block">COMPARE SMARTER.</span>
            <span className="mt-1 block bg-gradient-to-r from-red-500 via-rose-500 to-red-600 bg-clip-text text-transparent">
              FIND WHAT&apos;S MISSING.
            </span>
          </h1>

          <p className="animate-fade-up-delay-2 mx-auto mt-6 max-w-2xl text-base leading-relaxed text-zinc-600 sm:text-lg dark:text-zinc-400">
            Compare two Excel workbooks, discover missing records, detect changes, and generate professional reports in seconds.
          </p>

          <div className="animate-fade-up-delay-3 mt-9 flex flex-col items-center justify-center gap-4 sm:flex-row">
            <Button
              size="lg"
              onClick={() => navigate('/dashboard')}
              icon={<ArrowRight className="h-4 w-4" />}
              className="w-full sm:w-auto px-8"
            >
              Start Comparing
            </Button>
            <Button
              variant="outline"
              size="lg"
              onClick={scrollToFeatures}
              icon={<ChevronDown className="h-4 w-4" />}
              className="w-full sm:w-auto px-7"
            >
              Explore Features
            </Button>
          </div>

          {/* Minimalist Guarantee Strip */}
          <div className="animate-fade-up-delay-3 mt-10 flex flex-wrap items-center justify-center gap-x-8 gap-y-3 text-xs font-medium text-zinc-500 dark:text-zinc-400">
            <span className="inline-flex items-center gap-2">
              <FileSpreadsheet className="h-3.5 w-3.5 text-red-500" />
              .XLSX &amp; .XLS Support
            </span>
            <span className="inline-flex items-center gap-2">
              <Layers className="h-3.5 w-3.5 text-red-500" />
              Single &amp; Composite Keys
            </span>
            <span className="inline-flex items-center gap-2">
              <ShieldCheck className="h-3.5 w-3.5 text-red-500" />
              Original Files Never Modified
            </span>
          </div>

          {/* Layered 3D Floating Spreadsheet Comparison Panels */}
          <div className="animate-fade-up-delay-3">
            <FloatingSpreadsheetShowcase pointerOffset={heroPointer} />
          </div>
        </div>
      </section>

      {/* Features Section */}
      <section
        id="features"
        className="relative border-t border-zinc-200/80 bg-white/80 py-24 dark:border-zinc-800/80 dark:bg-zinc-950/60"
      >
        <div className="mx-auto max-w-7xl px-4 sm:px-8">
          <div className="max-w-2xl">
            <Badge tone="crimson">Capabilities</Badge>
            <h2 className="mt-4 font-display text-3xl font-bold tracking-tight text-zinc-950 sm:text-4xl dark:text-white">
              Precision reconciliation without spreadsheet guesswork.
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-zinc-600 sm:text-base dark:text-zinc-400">
              Built to distinguish true missing records from updated rows across multi-period registries, inventories, and compliance sheets.
            </p>
          </div>

          <div className="mt-12 grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
            {CORE_CAPABILITIES.map((feature) => {
              const Icon = feature.icon;
              return (
                <TiltSurface key={feature.title} maxTiltDeg={4.5} liftPx={4}>
                  <div className="group h-full rounded-2xl border border-zinc-200/90 bg-white p-6 surface-elevated surface-elevated-hover transition-colors duration-200 hover:border-red-500/35 dark:border-zinc-800/90 dark:bg-[#0e1015] dark:hover:border-red-500/40">
                    <div className="flex items-center justify-between">
                      <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-red-50 text-red-600 transition-colors group-hover:bg-red-600 group-hover:text-white dark:bg-red-500/12 dark:text-rose-400 dark:group-hover:bg-red-500 dark:group-hover:text-white">
                        <Icon className="h-5 w-5" />
                      </div>
                      <span className="font-mono text-[11px] font-medium text-zinc-400 dark:text-zinc-500">
                        {feature.tag}
                      </span>
                    </div>
                    <h3 className="mt-5 font-display text-base font-semibold text-zinc-950 dark:text-zinc-100">
                      {feature.title}
                    </h3>
                    <p className="mt-2 text-sm leading-relaxed text-zinc-600 dark:text-zinc-400">
                      {feature.description}
                    </p>
                  </div>
                </TiltSurface>
              );
            })}
          </div>
        </div>
      </section>

      {/* Architecture & Example Section */}
      <section
        id="architecture"
        className="border-t border-zinc-200/80 py-24 dark:border-zinc-800/80"
      >
        <div className="mx-auto grid max-w-7xl grid-cols-1 items-center gap-12 px-4 sm:px-8 lg:grid-cols-12">
          <div className="lg:col-span-6">
            <Badge tone="neutral">Comparison Architecture</Badge>
            <h2 className="mt-4 font-display text-3xl font-bold tracking-tight text-zinc-950 dark:text-white">
              Never misclassify a changed record as missing.
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-zinc-600 sm:text-base dark:text-zinc-400">
              EXCELCOMPARE separates record identification from field-level diffing. Even when an owner name or status changes between November and December, the record remains matched on its identifier key.
            </p>
            <ul className="mt-6 space-y-3 text-sm text-zinc-700 dark:text-zinc-300">
              <li className="flex items-center gap-2.5">
                <CheckCircle2 className="h-4 w-4 shrink-0 text-red-500" />
                <span>Single-column or multi-column composite key resolution</span>
              </li>
              <li className="flex items-center gap-2.5">
                <CheckCircle2 className="h-4 w-4 shrink-0 text-red-500" />
                <span>Column mapping across differently named period headers</span>
              </li>
              <li className="flex items-center gap-2.5">
                <FilePlus2 className="h-4 w-4 shrink-0 text-red-500" />
                <span>Exact Previous vs. Current value audit trail</span>
              </li>
            </ul>
          </div>

          <div className="lg:col-span-6">
            <TiltSurface maxTiltDeg={4} liftPx={3}>
              <div className="overflow-hidden rounded-2xl border border-zinc-200/90 bg-white surface-elevated dark:border-zinc-800/90 dark:bg-[#0e1015]">
                <div className="flex items-center justify-between border-b border-zinc-100 px-5 py-3.5 dark:border-zinc-800">
                  <span className="font-mono text-xs font-medium text-zinc-500">
                    Illustrative Logic Contract · RC Number Key
                  </span>
                  <Badge tone="crimson">Matched · Field Changed</Badge>
                </div>
                <div className="divide-y divide-zinc-100 text-xs dark:divide-zinc-800">
                  <div className="grid grid-cols-3 bg-zinc-50/80 px-5 py-2.5 font-semibold text-zinc-500 dark:bg-zinc-950/60 dark:text-zinc-400">
                    <span>Field</span>
                    <span>November (File A)</span>
                    <span>December (File B)</span>
                  </div>
                  <div className="grid grid-cols-3 px-5 py-3 font-mono">
                    <span className="text-zinc-500">RC Number</span>
                    <span className="text-zinc-900 dark:text-zinc-100">KA01AB1234</span>
                    <span className="text-zinc-900 dark:text-zinc-100">KA01AB1234</span>
                  </div>
                  <div className="grid grid-cols-3 bg-red-50/60 px-5 py-3 font-mono dark:bg-red-500/8">
                    <span className="font-semibold text-red-600 dark:text-rose-400">Owner</span>
                    <span className="text-zinc-600 dark:text-zinc-400">Rahul</span>
                    <span className="font-semibold text-red-600 dark:text-rose-400">Rahul Kumar</span>
                  </div>
                  <div className="grid grid-cols-3 px-5 py-3 font-mono">
                    <span className="text-zinc-500">Address</span>
                    <span className="text-zinc-700 dark:text-zinc-300">Bangalore</span>
                    <span className="text-zinc-700 dark:text-zinc-300">Bangalore</span>
                  </div>
                </div>
              </div>
            </TiltSurface>
          </div>
        </div>
      </section>

      {/* Security & Final CTA */}
      <section
        id="security"
        className="border-t border-zinc-200/80 bg-white/80 py-20 dark:border-zinc-800/80 dark:bg-zinc-950/70"
      >
        <div className="mx-auto flex max-w-5xl flex-col items-center justify-between gap-8 px-4 text-center sm:px-8 lg:flex-row lg:text-left">
          <div>
            <div className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-red-600 dark:text-rose-400">
              <ShieldCheck className="h-4 w-4" />
              <span>Security &amp; Privacy First</span>
            </div>
            <h2 className="mt-2 font-display text-2xl font-bold tracking-tight text-zinc-950 sm:text-3xl dark:text-white">
              Ready to stage your workbooks?
            </h2>
            <p className="mt-2 max-w-xl text-sm text-zinc-600 dark:text-zinc-400">
              Enter the workspace to verify live API health, inspect upload policies, and stage November &amp; December workbooks.
            </p>
          </div>
          <Button
            size="lg"
            onClick={() => navigate('/dashboard')}
            icon={<ArrowRight className="h-4 w-4" />}
            className="shrink-0 px-8"
          >
            Start Comparing
          </Button>
        </div>
      </section>
    </div>
  );
}

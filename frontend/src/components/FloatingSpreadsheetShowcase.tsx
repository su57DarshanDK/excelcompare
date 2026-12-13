import { ArrowLeftRight, FileSpreadsheet, GitCommitHorizontal } from 'lucide-react';
import { cn } from '../utils/cn';

interface FloatingSpreadsheetShowcaseProps {
  pointerOffset: { x: number; y: number };
}

export function FloatingSpreadsheetShowcase({
  pointerOffset,
}: FloatingSpreadsheetShowcaseProps) {
  const tiltX = pointerOffset.y * -4;
  const tiltY = pointerOffset.x * 5;

  return (
    <div
      aria-label="Illustrative 3D Excel comparison preview"
      className="relative mx-auto mt-14 max-w-5xl px-2 select-none"
    >
      {/* Subtle 3D volumetric platform glow under panels */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-x-12 -bottom-4 h-24 rounded-full bg-red-500/12 blur-3xl dark:bg-red-600/18"
      />

      <div className="grid grid-cols-1 items-center gap-5 lg:grid-cols-11 lg:gap-4">
        {/* Left 3D Panel: Period A (November) */}
        <div
          style={{
            transform: `perspective(1200px) rotateY(${(7 + tiltY).toFixed(2)}deg) rotateX(${(3 + tiltX).toFixed(2)}deg) translate3d(${(pointerOffset.x * -6).toFixed(1)}px, ${(pointerOffset.y * -4).toFixed(1)}px, 0)`,
          }}
          className="animate-float-slow transition-transform duration-200 ease-out lg:col-span-5"
        >
          <div className="overflow-hidden rounded-2xl border border-zinc-200/90 bg-white/95 text-left surface-elevated backdrop-blur-md dark:border-zinc-800/90 dark:bg-[#0e1015]/95">
            <div className="flex items-center justify-between border-b border-zinc-100 bg-zinc-50/80 px-4 py-2.5 dark:border-zinc-800/80 dark:bg-zinc-900/80">
              <div className="flex items-center gap-2">
                <FileSpreadsheet className="h-3.5 w-3.5 text-zinc-500 dark:text-zinc-400" />
                <span className="font-mono text-[11px] font-semibold text-zinc-800 dark:text-zinc-200">
                  NOVEMBER_FILE_A.xlsx
                </span>
              </div>
              <span className="rounded-md bg-zinc-200/80 px-2 py-0.5 font-mono text-[10px] font-medium text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300">
                Baseline
              </span>
            </div>

            <div className="font-mono text-[11px]">
              <div className="grid grid-cols-12 border-b border-zinc-100 bg-zinc-50/50 text-zinc-400 dark:border-zinc-800/70 dark:bg-zinc-950/40 dark:text-zinc-500">
                <span className="col-span-1 border-r border-zinc-100 px-2 py-1.5 text-center dark:border-zinc-800/70">
                  #
                </span>
                <span className="col-span-4 border-r border-zinc-100 px-2.5 py-1.5 dark:border-zinc-800/70">
                  A · RC Number
                </span>
                <span className="col-span-4 border-r border-zinc-100 px-2.5 py-1.5 dark:border-zinc-800/70">
                  B · Owner
                </span>
                <span className="col-span-3 px-2.5 py-1.5">C · City</span>
              </div>

              <div className="grid grid-cols-12 border-b border-zinc-100/80 dark:border-zinc-800/60">
                <span className="col-span-1 border-r border-zinc-100 px-2 py-2 text-center text-zinc-400 dark:border-zinc-800/60">
                  1
                </span>
                <span className="col-span-4 border-r border-zinc-100 px-2.5 py-2 font-medium text-zinc-900 dark:border-zinc-800/60 dark:text-zinc-100">
                  KA01AB1234
                </span>
                <span className="col-span-4 border-r border-zinc-100 px-2.5 py-2 text-amber-700 bg-amber-50/70 dark:border-zinc-800/60 dark:bg-amber-500/10 dark:text-amber-300">
                  Rahul
                </span>
                <span className="col-span-3 px-2.5 py-2 text-zinc-600 dark:text-zinc-400">
                  Bangalore
                </span>
              </div>

              <div className="grid grid-cols-12 border-b border-zinc-100/80 dark:border-zinc-800/60">
                <span className="col-span-1 border-r border-zinc-100 px-2 py-2 text-center text-zinc-400 dark:border-zinc-800/60">
                  2
                </span>
                <span className="col-span-4 border-r border-zinc-100 px-2.5 py-2 text-zinc-700 dark:border-zinc-800/60 dark:text-zinc-300">
                  KA02CD5678
                </span>
                <span className="col-span-4 border-r border-zinc-100 px-2.5 py-2 text-zinc-700 dark:border-zinc-800/60 dark:text-zinc-300">
                  Priya Nair
                </span>
                <span className="col-span-3 px-2.5 py-2 text-zinc-600 dark:text-zinc-400">
                  Mysore
                </span>
              </div>

              <div className="grid grid-cols-12 bg-red-50/70 dark:bg-red-500/10">
                <span className="col-span-1 border-r border-red-200/60 px-2 py-2 text-center text-red-500 dark:border-red-500/20">
                  3
                </span>
                <span className="col-span-4 border-r border-red-200/60 px-2.5 py-2 font-medium text-red-700 dark:border-red-500/20 dark:text-rose-300">
                  KA05EF9012
                </span>
                <span className="col-span-4 border-r border-red-200/60 px-2.5 py-2 text-red-600/90 dark:border-red-500/20 dark:text-rose-300/80">
                  Arjun Rao
                </span>
                <span className="col-span-3 px-2.5 py-2 text-red-600/80 dark:text-rose-300/80">
                  Hubli
                </span>
              </div>
            </div>
          </div>
        </div>

        {/* Center 3D Reconciliation Bridge */}
        <div
          style={{
            transform: `perspective(1000px) translate3d(${(pointerOffset.x * 4).toFixed(1)}px, ${(pointerOffset.y * 4).toFixed(1)}px, 24px)`,
          }}
          className="z-10 flex flex-col items-center justify-center gap-2 transition-transform duration-200 ease-out lg:col-span-1"
        >
          <div className="flex h-11 w-11 items-center justify-center rounded-2xl border border-red-500/30 bg-gradient-to-b from-red-500 to-rose-600 text-white shadow-[0_8px_24px_rgba(225,29,72,0.42),inset_0_1px_0_rgba(255,255,255,0.3)]">
            <ArrowLeftRight className="h-4 w-4" />
          </div>
          <span className="rounded-full border border-zinc-200 bg-white/90 px-2 py-0.5 font-mono text-[10px] font-medium text-zinc-600 shadow-xs dark:border-zinc-800 dark:bg-zinc-900/90 dark:text-zinc-300">
            KEY DIFF
          </span>
        </div>

        {/* Right 3D Panel: Period B (December) */}
        <div
          style={{
            transform: `perspective(1200px) rotateY(${(-7 + tiltY).toFixed(2)}deg) rotateX(${(3 + tiltX).toFixed(2)}deg) translate3d(${(pointerOffset.x * 6).toFixed(1)}px, ${(pointerOffset.y * -4).toFixed(1)}px, 0)`,
          }}
          className="animate-float-slow-alt transition-transform duration-200 ease-out lg:col-span-5"
        >
          <div className="overflow-hidden rounded-2xl border border-zinc-200/90 bg-white/95 text-left surface-elevated backdrop-blur-md dark:border-zinc-800/90 dark:bg-[#0e1015]/95">
            <div className="flex items-center justify-between border-b border-zinc-100 bg-zinc-50/80 px-4 py-2.5 dark:border-zinc-800/80 dark:bg-zinc-900/80">
              <div className="flex items-center gap-2">
                <FileSpreadsheet className="h-3.5 w-3.5 text-red-500" />
                <span className="font-mono text-[11px] font-semibold text-zinc-800 dark:text-zinc-200">
                  DECEMBER_FILE_B.xlsx
                </span>
              </div>
              <span className="rounded-md bg-red-50 px-2 py-0.5 font-mono text-[10px] font-semibold text-red-600 dark:bg-red-500/15 dark:text-rose-300">
                Target
              </span>
            </div>

            <div className="font-mono text-[11px]">
              <div className="grid grid-cols-12 border-b border-zinc-100 bg-zinc-50/50 text-zinc-400 dark:border-zinc-800/70 dark:bg-zinc-950/40 dark:text-zinc-500">
                <span className="col-span-1 border-r border-zinc-100 px-2 py-1.5 text-center dark:border-zinc-800/70">
                  #
                </span>
                <span className="col-span-4 border-r border-zinc-100 px-2.5 py-1.5 dark:border-zinc-800/70">
                  A · RC Number
                </span>
                <span className="col-span-4 border-r border-zinc-100 px-2.5 py-1.5 dark:border-zinc-800/70">
                  B · Owner
                </span>
                <span className="col-span-3 px-2.5 py-1.5">C · Status</span>
              </div>

              <div className="grid grid-cols-12 border-b border-zinc-100/80 dark:border-zinc-800/60">
                <span className="col-span-1 border-r border-zinc-100 px-2 py-2 text-center text-zinc-400 dark:border-zinc-800/60">
                  1
                </span>
                <span className="col-span-4 border-r border-zinc-100 px-2.5 py-2 font-medium text-zinc-900 dark:border-zinc-800/60 dark:text-zinc-100">
                  KA01AB1234
                </span>
                <span className="col-span-4 border-r border-zinc-100 bg-amber-50/80 px-2.5 py-2 font-semibold text-amber-800 dark:border-zinc-800/60 dark:bg-amber-500/15 dark:text-amber-300">
                  Rahul Kumar
                </span>
                <span className="col-span-3 px-2.5 py-2 text-amber-700 dark:text-amber-300">
                  Changed
                </span>
              </div>

              <div className="grid grid-cols-12 border-b border-zinc-100/80 dark:border-zinc-800/60">
                <span className="col-span-1 border-r border-zinc-100 px-2 py-2 text-center text-zinc-400 dark:border-zinc-800/60">
                  2
                </span>
                <span className="col-span-4 border-r border-zinc-100 px-2.5 py-2 text-zinc-700 dark:border-zinc-800/60 dark:text-zinc-300">
                  KA02CD5678
                </span>
                <span className="col-span-4 border-r border-zinc-100 px-2.5 py-2 text-zinc-700 dark:border-zinc-800/60 dark:text-zinc-300">
                  Priya Nair
                </span>
                <span className="col-span-3 px-2.5 py-2 text-emerald-600 dark:text-emerald-400">
                  Matched
                </span>
              </div>

              <div className="grid grid-cols-12 bg-emerald-50/60 dark:bg-emerald-500/10">
                <span className="col-span-1 border-r border-emerald-200/60 px-2 py-2 text-center text-emerald-600 dark:border-emerald-500/20 dark:text-emerald-400">
                  3
                </span>
                <span className="col-span-4 border-r border-emerald-200/60 px-2.5 py-2 font-medium text-emerald-800 dark:border-emerald-500/20 dark:text-emerald-300">
                  KA09GH3456
                </span>
                <span className="col-span-4 border-r border-emerald-200/60 px-2.5 py-2 text-emerald-700 dark:border-emerald-500/20 dark:text-emerald-300/90">
                  Neha Verma
                </span>
                <span className="col-span-3 px-2.5 py-2 text-emerald-700 dark:text-emerald-300">
                  New
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Caption strip clarifying architectural example */}
      <div className="mt-4 flex flex-wrap items-center justify-center gap-4 text-[11px] text-zinc-500 dark:text-zinc-400">
        <span className="inline-flex items-center gap-1.5">
          <GitCommitHorizontal className="h-3.5 w-3.5 text-red-500" />
          <span>Illustrative Schema Preview:</span>
        </span>
        <span className={cn('inline-flex items-center gap-1.5')}>
          <span className="h-2 w-2 rounded-full bg-red-500" />
          Missing Row (`KA05EF9012`)
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-full bg-amber-500" />
          Field Edit Preserved (`Rahul &rarr; Rahul Kumar`)
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-full bg-emerald-500" />
          New Addition (`KA09GH3456`)
        </span>
      </div>
    </div>
  );
}

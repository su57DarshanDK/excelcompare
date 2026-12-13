import { useCallback, useEffect, useRef, useState } from 'react';
import { ArrowRight } from 'lucide-react';
import { BrandMark } from '../assets/brandLogo';
import { cn } from '../utils/cn';
import { ParticleCanvas } from './ParticleCanvas';

export const INTRO_SESSION_KEY = 'excelcompare.intro_seen.v1';

// Timing breakdown (~3.5s total):
// 0.0-0.5s: Background & ambient red glow | 0.45-1.25s: Brand reveal & sweep
// 1.25-1.75s: Tagline reveal | 1.7-2.65s: Progress line | 2.7-3.5s: Fade out -> Dashboard
const INTRO_EXIT_START_MS = 2700;
const INTRO_COMPLETE_MS = 3500;
const INTRO_SKIP_FADE_MS = 320;
const INTRO_SAFETY_TIMEOUT_MS = 4500;

export function shouldShowCinematicIntro(pathname: string): boolean {
  try {
    if (pathname.endsWith('/print')) {
      return false;
    }
    if (
      typeof window !== 'undefined' &&
      window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches
    ) {
      sessionStorage.setItem(INTRO_SESSION_KEY, '1');
      return false;
    }
    return sessionStorage.getItem(INTRO_SESSION_KEY) !== '1';
  } catch {
    return false;
  }
}

function markIntroSeen(): void {
  try {
    sessionStorage.setItem(INTRO_SESSION_KEY, '1');
  } catch {
    // Ignore storage errors in restricted environments
  }
}

interface CinematicIntroProps {
  onComplete: () => void;
}

export function CinematicIntro({ onComplete }: CinematicIntroProps) {
  const [exiting, setExiting] = useState(false);
  const completedRef = useRef(false);

  const finishImmediately = useCallback(() => {
    if (completedRef.current) return;
    completedRef.current = true;
    markIntroSeen();
    onComplete();
  }, [onComplete]);

  const handleSkip = useCallback(() => {
    if (completedRef.current || exiting) return;
    markIntroSeen();
    setExiting(true);
    window.setTimeout(finishImmediately, INTRO_SKIP_FADE_MS);
  }, [exiting, finishImmediately]);

  useEffect(() => {
    try {
      if (window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches) {
        finishImmediately();
        return;
      }
    } catch {
      finishImmediately();
      return;
    }

    const exitTimer = window.setTimeout(() => {
      markIntroSeen();
      setExiting(true);
    }, INTRO_EXIT_START_MS);

    const doneTimer = window.setTimeout(finishImmediately, INTRO_COMPLETE_MS);
    const safetyTimer = window.setTimeout(finishImmediately, INTRO_SAFETY_TIMEOUT_MS);

    return () => {
      window.clearTimeout(exitTimer);
      window.clearTimeout(doneTimer);
      window.clearTimeout(safetyTimer);
    };
  }, [finishImmediately]);

  return (
    <div
      role="region"
      aria-label="ExcelCompare launch intro"
      className={cn(
        'fixed inset-0 z-[100] flex flex-col items-center justify-center overflow-hidden bg-[#171B1D] px-6 text-[#F0EEE8] transition-all duration-700 ease-out select-none',
        exiting ? 'pointer-events-none scale-[1.015] opacity-0' : 'opacity-100'
      )}
    >
      {/* STEP 1: Obsidian + Warm Sage & Champagne Ambient Lighting */}
      <div
        aria-hidden="true"
        className="animate-intro-ambient pointer-events-none absolute inset-0"
      >
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_50%_44%,rgba(168,187,174,0.16),rgba(198,173,131,0.06)_36%,rgba(23,27,29,0.97)_74%)]" />
        <div
          className="absolute inset-0 opacity-[0.06]"
          style={{
            backgroundImage:
              'linear-gradient(to right, rgba(217,221,224,0.35) 1px, transparent 1px), linear-gradient(to bottom, rgba(217,221,224,0.35) 1px, transparent 1px)',
            backgroundSize: '44px 28px',
          }}
        />
        <ParticleCanvas theme="dark" variant="hero" />
      </div>

      {/* Subtle Skip Intro Action */}
      <button
        type="button"
        onClick={handleSkip}
        className="animate-intro-ambient absolute top-5 right-5 z-20 inline-flex items-center gap-1.5 rounded-full border border-[#89939A]/45 bg-[#303638]/75 px-3.5 py-1.5 text-xs font-medium text-[#D9DDE0] backdrop-blur-md transition-colors hover:border-[#A8BBAE] hover:bg-[#303638] hover:text-[#F0EEE8] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#A8BBAE] sm:top-7 sm:right-7 cursor-pointer"
      >
        <span>Skip Intro</span>
        <ArrowRight className="h-3 w-3" />
      </button>

      {/* Center Stage */}
      <div className="relative z-10 flex w-full max-w-2xl flex-col items-center text-center">
        {/* STEP 2: Pearl & Sage Brand Reveal with Warm Champagne/Pearl Light Sweep */}
        <div className="animate-intro-logo flex flex-col items-center gap-4 sm:flex-row sm:gap-5">
          <div className="relative flex h-16 w-16 items-center justify-center rounded-2xl border border-[#C6AD83]/45 bg-[#303638]/90 shadow-[0_0_40px_-8px_rgba(168,187,174,0.34)]">
            <BrandMark className="h-11 w-11" />
          </div>

          <div className="relative overflow-hidden py-1">
            <h1 className="font-display text-4xl font-extrabold tracking-tight text-[#F0EEE8] sm:text-5xl">
              EXCEL
              <span className="bg-gradient-to-r from-[#D9DDE0] via-[#A8BBAE] to-[#F0EEE8] bg-clip-text text-transparent">
                COMPARE
              </span>
            </h1>
            <div
              aria-hidden="true"
              className="animate-intro-sweep pointer-events-none absolute inset-y-0 left-0 w-1/3 bg-gradient-to-r from-transparent via-[#F0EEE8]/45 to-transparent blur-[2px]"
            />
          </div>
        </div>

        {/* STEP 3: Tagline */}
        <p className="animate-intro-tagline mt-5 font-mono text-xs font-semibold tracking-[0.24em] text-[#89939A] uppercase sm:text-sm">
          COMPARE SMARTER.{' '}
          <span className="text-[#A8BBAE]">FIND WHAT&apos;S MISSING.</span>
        </p>

        {/* STEP 4: Thin Animated Sage & Champagne Progress Line */}
        <div
          aria-hidden="true"
          className="mt-8 h-[2px] w-56 overflow-hidden rounded-full bg-[#303638] sm:w-72"
        >
          <div className="animate-intro-progress h-full w-full rounded-full bg-gradient-to-r from-[#60796A] via-[#A8BBAE] to-[#C6AD83] shadow-[0_0_12px_rgba(168,187,174,0.45)]" />
        </div>
      </div>
    </div>
  );
}

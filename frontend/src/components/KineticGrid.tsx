import { useEffect, useRef } from 'react';
import type { ThemeMode } from '../hooks/useTheme';
import { cn } from '../utils/cn';

interface KineticGridProps {
  theme: ThemeMode;
  className?: string;
}

interface RippleWave {
  x: number;
  y: number;
  startTime: number;
  maxRadius: number;
}

/**
 * Interactive Kinetic Grid background rendered with Canvas 2D:
 * - Soft Silver dot matrix over Obsidian / Pearl surfaces
 * - Restrained Sage Green cursor illumination + gentle dot attraction
 * - Champagne-White outward click ripples
 * - GPU/CPU-friendly: listens on window without React state updates and honors prefers-reduced-motion
 */
export function KineticGrid({ theme, className }: KineticGridProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const prefersReducedMotion =
      window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches ?? false;
    const isCoarsePointer =
      window.matchMedia?.('(hover: none) and (pointer: coarse)')?.matches ?? false;

    let width = 0;
    let height = 0;
    let dpr = 1;
    let spacing = 28;
    let cols = 0;
    let rows = 0;

    // Smoothed pointer state (no React re-renders)
    const pointer = {
      x: -9999,
      y: -9999,
      targetX: -9999,
      targetY: -9999,
      active: false,
    };

    const ripples: RippleWave[] = [];
    let rafId = 0;

    const configureGrid = () => {
      width = window.innerWidth;
      height = window.innerHeight;
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      spacing = width < 768 ? 36 : 28;
      cols = Math.ceil(width / spacing) + 2;
      rows = Math.ceil(height / spacing) + 2;

      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      canvas.style.width = `${width}px`;
      canvas.style.height = `${height}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    const drawFrame = (now: number) => {
      const isDark = theme === 'dark';
      ctx.clearRect(0, 0, width, height);

      // Smooth pointer tracking
      if (pointer.active) {
        pointer.x += (pointer.targetX - pointer.x) * 0.16;
        pointer.y += (pointer.targetY - pointer.y) * 0.16;
      }

      // Prune finished click ripples (1.5s lifetime)
      for (let i = ripples.length - 1; i >= 0; i--) {
        if (now - ripples[i].startTime > 1500) {
          ripples.splice(i, 1);
        }
      }

      // Subtle warm Pearl / Sage ambient pools (top-right sage mist + bottom-left warm steel haze)
      const glowTopRight = ctx.createRadialGradient(
        width * 0.78,
        height * 0.18,
        0,
        width * 0.78,
        height * 0.18,
        Math.max(width, height) * 0.46
      );
      glowTopRight.addColorStop(
        0,
        isDark ? 'rgba(168, 187, 174, 0.11)' : 'rgba(96, 121, 106, 0.065)'
      );
      glowTopRight.addColorStop(
        0.5,
        isDark ? 'rgba(96, 121, 106, 0.04)' : 'rgba(137, 147, 154, 0.025)'
      );
      glowTopRight.addColorStop(1, 'rgba(0, 0, 0, 0)');
      ctx.fillStyle = glowTopRight;
      ctx.fillRect(0, 0, width, height);

      const glowBottomLeft = ctx.createRadialGradient(
        width * 0.2,
        height * 0.85,
        0,
        width * 0.2,
        height * 0.85,
        Math.max(width, height) * 0.38
      );
      glowBottomLeft.addColorStop(
        0,
        isDark ? 'rgba(198, 173, 131, 0.06)' : 'rgba(198, 173, 131, 0.045)'
      );
      glowBottomLeft.addColorStop(1, 'rgba(0, 0, 0, 0)');
      ctx.fillStyle = glowBottomLeft;
      ctx.fillRect(0, 0, width, height);

      // Restrained Sage cursor illumination
      if (pointer.active && !prefersReducedMotion) {
        const cursorGlow = ctx.createRadialGradient(
          pointer.x,
          pointer.y,
          0,
          pointer.x,
          pointer.y,
          195
        );
        cursorGlow.addColorStop(
          0,
          isDark ? 'rgba(168, 187, 174, 0.12)' : 'rgba(96, 121, 106, 0.075)'
        );
        cursorGlow.addColorStop(1, 'rgba(0, 0, 0, 0)');
        ctx.fillStyle = cursorGlow;
        ctx.fillRect(0, 0, width, height);
      }

      const attractRadius = 175;
      const attractRadiusSq = attractRadius * attractRadius;
      const maxPull = isCoarsePointer ? 0 : 10;
      const offsetX = (width % spacing) * 0.5;
      const offsetY = (height % spacing) * 0.5;
      const timeSec = now * 0.001;

      for (let row = 0; row < rows; row++) {
        const baseY = row * spacing + offsetY - spacing * 0.5;
        for (let col = 0; col < cols; col++) {
          const baseX = col * spacing + offsetX - spacing * 0.5;

          let drawX = baseX;
          let drawY = baseY;
          let sageMix = 0;
          let rippleChampagneMix = 0;
          let extraRadius = 0;

          // Subtle organic wave drift across the grid
          if (!prefersReducedMotion) {
            const wave = Math.sin(col * 0.35 + row * 0.25 + timeSec * 1.15);
            sageMix += Math.max(0, wave) * 0.08;
            if (!isCoarsePointer) {
              drawY += wave * 0.7;
            }
          }

          // Cursor warp: subtly pull grid dots toward the pointer with restrained Sage glow
          if (pointer.active && !prefersReducedMotion && maxPull > 0) {
            const dx = pointer.x - baseX;
            const dy = pointer.y - baseY;
            const distSq = dx * dx + dy * dy;
            if (distSq > 0.01 && distSq < attractRadiusSq) {
              const dist = Math.sqrt(distSq);
              const t = 1 - dist / attractRadius;
              const smooth = t * t * (3 - 2 * t);
              const pull = smooth * maxPull;
              drawX += (dx / dist) * pull;
              drawY += (dy / dist) * pull;
              sageMix = Math.max(sageMix, smooth * 0.92);
              extraRadius = Math.max(extraRadius, smooth * 1.35);
            }
          }

          // Champagne-White outward click ripples
          if (!prefersReducedMotion && ripples.length > 0) {
            for (let rIdx = 0; rIdx < ripples.length; rIdx++) {
              const ripple = ripples[rIdx];
              const age = (now - ripple.startTime) / 1000;
              const currentRadius = age * 360;
              const bandWidth = 75;

              const rdx = baseX - ripple.x;
              const rdy = baseY - ripple.y;
              const rDist = Math.sqrt(rdx * rdx + rdy * rdy);
              const delta = Math.abs(rDist - currentRadius);

              if (delta < bandWidth && rDist > 0.5) {
                const lifeFade = Math.max(0, 1 - currentRadius / ripple.maxRadius);
                const crest = Math.cos((delta / bandWidth) * (Math.PI * 0.5));
                const intensity = crest * crest * lifeFade;
                const push = intensity * 12;

                drawX += (rdx / rDist) * push;
                drawY += (rdy / rDist) * push;
                rippleChampagneMix = Math.max(rippleChampagneMix, intensity);
                sageMix = Math.max(sageMix, intensity * 0.85);
                extraRadius = Math.max(extraRadius, intensity * 1.6);
              }
            }
          }

          // Base restrained sage ambient zone near top-right hero area
          const dTopRight = Math.hypot(baseX - width * 0.8, baseY - height * 0.2);
          if (dTopRight < 260) {
            sageMix = Math.max(sageMix, (1 - dTopRight / 260) * 0.36);
          }

          const dotRadius = (width < 768 ? 1.05 : 1.15) + extraRadius;

          if (rippleChampagneMix > 0.16) {
            const alpha = Math.min(0.95, (isDark ? 0.38 : 0.3) + rippleChampagneMix * 0.56);
            ctx.fillStyle = isDark
              ? `rgba(229, 215, 190, ${alpha.toFixed(3)})`
              : `rgba(146, 122, 82, ${alpha.toFixed(3)})`;
          } else if (sageMix > 0.14) {
            const alpha = Math.min(
              0.88,
              (isDark ? 0.24 : 0.18) + sageMix * (isDark ? 0.62 : 0.46)
            );
            ctx.fillStyle = isDark
              ? `rgba(168, 187, 174, ${alpha.toFixed(3)})`
              : `rgba(96, 121, 106, ${alpha.toFixed(3)})`;
          } else {
            const baseAlpha = isDark ? 0.17 + sageMix * 0.34 : 0.18 + sageMix * 0.28;
            ctx.fillStyle = isDark
              ? `rgba(217, 221, 224, ${baseAlpha.toFixed(3)})`
              : `rgba(137, 147, 154, ${baseAlpha.toFixed(3)})`;
          }

          ctx.beginPath();
          ctx.arc(drawX, drawY, dotRadius, 0, Math.PI * 2);
          ctx.fill();
        }
      }
    };

    const tick = (now: number) => {
      drawFrame(now);
      rafId = window.requestAnimationFrame(tick);
    };

    const handlePointerMove = (e: PointerEvent) => {
      pointer.targetX = e.clientX;
      pointer.targetY = e.clientY;
      if (!pointer.active) {
        pointer.x = e.clientX;
        pointer.y = e.clientY;
        pointer.active = true;
      }
    };

    const handlePointerLeave = () => {
      pointer.active = false;
    };

    const handlePointerDown = (e: PointerEvent) => {
      if (prefersReducedMotion) return;
      ripples.push({
        x: e.clientX,
        y: e.clientY,
        startTime: performance.now(),
        maxRadius: Math.hypot(width, height) * 0.65,
      });
      if (ripples.length > 5) {
        ripples.shift();
      }
    };

    configureGrid();
    window.addEventListener('resize', configureGrid);

    if (prefersReducedMotion) {
      drawFrame(performance.now());
    } else {
      if (!isCoarsePointer) {
        window.addEventListener('pointermove', handlePointerMove, { passive: true });
        window.addEventListener('pointerleave', handlePointerLeave);
      }
      window.addEventListener('pointerdown', handlePointerDown, { passive: true });
      rafId = window.requestAnimationFrame(tick);
    }

    return () => {
      window.cancelAnimationFrame(rafId);
      window.removeEventListener('resize', configureGrid);
      window.removeEventListener('pointermove', handlePointerMove);
      window.removeEventListener('pointerleave', handlePointerLeave);
      window.removeEventListener('pointerdown', handlePointerDown);
    };
  }, [theme]);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      className={cn('pointer-events-none absolute inset-0 h-full w-full', className)}
    />
  );
}

import { useEffect, useRef } from 'react';
import type { ThemeMode } from '../hooks/useTheme';
import { cn } from '../utils/cn';

export type ParticleIntensity = 'hero' | 'dashboard' | 'workspace' | 'ambient';

interface ParticleCanvasProps {
  theme: ThemeMode;
  variant?: ParticleIntensity;
  className?: string;
}

interface DepthParticle {
  x: number;
  y: number;
  z: number; // Depth factor: 0.18 (far) -> 1.0 (near foreground)
  vx: number;
  vy: number;
  baseVx: number;
  baseVy: number;
  radius: number;
  alpha: number;
  isPlatinum: boolean;
}

interface ActiveCell {
  col: number;
  row: number;
  phase: number;
}

interface IntensityProfile {
  maxCount: number;
  minCount: number;
  densityDivisor: number;
  maxParallax: number;
  gridAlpha: number;
  glowAlphaDark: number;
  glowAlphaLight: number;
  linkDistance: number;
  driftSpeed: number;
  interactionRadius: number;
}

const INTENSITY_PROFILES: Record<ParticleIntensity, IntensityProfile> = {
  hero: {
    maxCount: 84,
    minCount: 34,
    densityDivisor: 16500,
    maxParallax: 26,
    gridAlpha: 0.055,
    glowAlphaDark: 0.11,
    glowAlphaLight: 0.06,
    linkDistance: 120,
    driftSpeed: 0.24,
    interactionRadius: 175,
  },
  dashboard: {
    maxCount: 36,
    minCount: 16,
    densityDivisor: 34000,
    maxParallax: 14,
    gridAlpha: 0.032,
    glowAlphaDark: 0.055,
    glowAlphaLight: 0.03,
    linkDistance: 0,
    driftSpeed: 0.14,
    interactionRadius: 115,
  },
  workspace: {
    maxCount: 24,
    minCount: 12,
    densityDivisor: 46000,
    maxParallax: 9,
    gridAlpha: 0.022,
    glowAlphaDark: 0.035,
    glowAlphaLight: 0.02,
    linkDistance: 0,
    driftSpeed: 0.1,
    interactionRadius: 90,
  },
  ambient: {
    maxCount: 28,
    minCount: 14,
    densityDivisor: 40000,
    maxParallax: 10,
    gridAlpha: 0.025,
    glowAlphaDark: 0.04,
    glowAlphaLight: 0.022,
    linkDistance: 0,
    driftSpeed: 0.11,
    interactionRadius: 95,
  },
};

export function ParticleCanvas({
  theme,
  variant = 'hero',
  className,
}: ParticleCanvasProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const profile = INTENSITY_PROFILES[variant] ?? INTENSITY_PROFILES.hero;
    const motionQuery = window.matchMedia?.('(prefers-reduced-motion: reduce)');
    let prefersReducedMotion = Boolean(motionQuery?.matches);

    let width = 0;
    let height = 0;
    let dpr = 1;
    let animationFrameId: number | null = null;
    let particles: DepthParticle[] = [];
    let activeCells: ActiveCell[] = [];
    let frameTime = 0;

    const pointer = {
      px: 0,
      py: 0,
      normX: 0,
      normY: 0,
      smoothNormX: 0,
      smoothNormY: 0,
      smoothPx: 0,
      smoothPy: 0,
      active: false,
    };

    const initScene = () => {
      const area = Math.max(1, width * height);
      const targetCount = Math.min(
        profile.maxCount,
        Math.max(profile.minCount, Math.floor(area / profile.densityDivisor))
      );

      particles = Array.from({ length: targetCount }, (_, idx) => {
        // Assign across 3 depth tiers for balanced 3D parallax stratification
        const tierRoll = idx % 5;
        const z =
          tierRoll === 0
            ? 0.78 + Math.random() * 0.22 // Foreground tier
            : tierRoll <= 2
              ? 0.44 + Math.random() * 0.3 // Midground tier
              : 0.18 + Math.random() * 0.24; // Far background tier

        const angle = Math.random() * Math.PI * 2;
        const speed = (0.06 + Math.random() * profile.driftSpeed) * (0.45 + z * 0.75);
        const baseVx = Math.cos(angle) * speed;
        const baseVy = Math.sin(angle) * speed;

        return {
          x: Math.random() * width,
          y: Math.random() * height,
          z,
          vx: baseVx,
          vy: baseVy,
          baseVx,
          baseVy,
          radius: 0.75 + z * (variant === 'hero' ? 1.85 : 1.3),
          alpha: 0.12 + z * (variant === 'hero' ? 0.52 : 0.32),
          isPlatinum: idx % 3 === 0,
        };
      });

      const cellCount = variant === 'hero' ? 6 : 3;
      activeCells = Array.from({ length: cellCount }, (_, idx) => ({
        col: 2 + ((idx * 3) % Math.max(4, Math.floor(width / 110))),
        row: 1 + ((idx * 2) % Math.max(3, Math.floor(height / 48))),
        phase: idx * 1.4,
      }));

      pointer.smoothPx = width * 0.5;
      pointer.smoothPy = height * 0.42;
    };

    const resize = () => {
      const parent = canvas.parentElement;
      if (!parent) return;
      const rect = parent.getBoundingClientRect();
      width = rect.width;
      height = rect.height;
      dpr = Math.min(window.devicePixelRatio || 1, 2);

      canvas.width = Math.max(1, Math.floor(width * dpr));
      canvas.height = Math.max(1, Math.floor(height * dpr));
      canvas.style.width = `${width}px`;
      canvas.style.height = `${height}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      initScene();
    };

    const drawSpreadsheetGrid = (isDark: boolean) => {
      const colW = 108;
      const rowH = 44;
      const shiftX = -pointer.smoothNormX * (profile.maxParallax * 0.35);
      const shiftY = -pointer.smoothNormY * (profile.maxParallax * 0.35);

      const lineColor = isDark
        ? `rgba(244, 244, 245, ${profile.gridAlpha})`
        : `rgba(24, 24, 27, ${profile.gridAlpha * 0.9})`;

      ctx.save();
      ctx.strokeStyle = lineColor;
      ctx.lineWidth = 1;

      const offsetX = ((shiftX % colW) + colW) % colW;
      const offsetY = ((shiftY % rowH) + rowH) % rowH;

      ctx.beginPath();
      for (let x = offsetX; x < width; x += colW) {
        ctx.moveTo(x, 0);
        ctx.lineTo(x, height);
      }
      for (let y = offsetY; y < height; y += rowH) {
        ctx.moveTo(0, y);
        ctx.lineTo(width, y);
      }
      ctx.stroke();

      // Subtle highlighted spreadsheet cells drifting in background
      const sageCellRgb = isDark ? '168, 187, 174' : '96, 121, 106';
      for (const cell of activeCells) {
        const pulse = 0.5 + 0.5 * Math.sin(frameTime * 0.018 + cell.phase);
        const cx = cell.col * colW + offsetX;
        const cy = cell.row * rowH + offsetY;
        if (cx < width && cy < height) {
          ctx.fillStyle = `rgba(${sageCellRgb}, ${(0.012 + pulse * 0.025).toFixed(3)})`;
          ctx.fillRect(cx + 1, cy + 1, colW - 2, rowH - 2);
          ctx.strokeStyle = `rgba(${sageCellRgb}, ${(0.04 + pulse * 0.06).toFixed(3)})`;
          ctx.strokeRect(cx + 0.5, cy + 0.5, colW - 1, rowH - 1);
        }
      }

      // Soft radial edge mask so grid gently fades near edges/center readability
      const mask = ctx.createRadialGradient(
        width * 0.5,
        height * 0.45,
        Math.min(width, height) * 0.12,
        width * 0.5,
        height * 0.5,
        Math.max(width, height) * 0.72
      );
      if (isDark) {
        mask.addColorStop(0, 'rgba(7, 7, 9, 0.25)');
        mask.addColorStop(0.65, 'rgba(7, 7, 9, 0.0)');
        mask.addColorStop(1, 'rgba(7, 7, 9, 0.85)');
      } else {
        mask.addColorStop(0, 'rgba(250, 250, 250, 0.28)');
        mask.addColorStop(0.65, 'rgba(250, 250, 250, 0.0)');
        mask.addColorStop(1, 'rgba(250, 250, 250, 0.85)');
      }
      ctx.fillStyle = mask;
      ctx.fillRect(0, 0, width, height);
      ctx.restore();
    };

    const drawVolumetricLighting = (isDark: boolean) => {
      const glowAlpha = isDark ? profile.glowAlphaDark : profile.glowAlphaLight;
      const sageRgb = isDark ? '168, 187, 174' : '96, 121, 106';
      const champagneRgb = isDark ? '198, 173, 131' : '146, 122, 82';

      // Static volumetric upper-center sage haze
      const ambientX = width * 0.5 + pointer.smoothNormX * 28;
      const ambientY = height * 0.34 + pointer.smoothNormY * 18;
      const ambientGrad = ctx.createRadialGradient(
        ambientX,
        ambientY,
        0,
        ambientX,
        ambientY,
        Math.max(width, height) * 0.48
      );
      ambientGrad.addColorStop(0, `rgba(${sageRgb}, ${glowAlpha})`);
      ambientGrad.addColorStop(0.5, `rgba(${champagneRgb}, ${(glowAlpha * 0.34).toFixed(4)})`);
      ambientGrad.addColorStop(1, `rgba(${sageRgb}, 0)`);
      ctx.fillStyle = ambientGrad;
      ctx.fillRect(0, 0, width, height);

      // Subtle cursor volumetric spotlight
      if (pointer.active) {
        const spotRadius = variant === 'hero' ? 260 : 180;
        const spotGrad = ctx.createRadialGradient(
          pointer.smoothPx,
          pointer.smoothPy,
          0,
          pointer.smoothPx,
          pointer.smoothPy,
          spotRadius
        );
        spotGrad.addColorStop(0, `rgba(${sageRgb}, ${(glowAlpha * 0.85).toFixed(4)})`);
        spotGrad.addColorStop(1, `rgba(${sageRgb}, 0)`);
        ctx.fillStyle = spotGrad;
        ctx.fillRect(0, 0, width, height);
      }
    };

    const drawFrame = (animate: boolean) => {
      ctx.clearRect(0, 0, width, height);
      const isDark = theme === 'dark';

      if (animate) {
        frameTime += 1;
        const targetNormX = pointer.active ? pointer.normX : 0;
        const targetNormY = pointer.active ? pointer.normY : 0;
        pointer.smoothNormX += (targetNormX - pointer.smoothNormX) * 0.06;
        pointer.smoothNormY += (targetNormY - pointer.smoothNormY) * 0.06;

        if (pointer.active) {
          pointer.smoothPx += (pointer.px - pointer.smoothPx) * 0.1;
          pointer.smoothPy += (pointer.py - pointer.smoothPy) * 0.1;
        }
      }

      drawSpreadsheetGrid(isDark);
      drawVolumetricLighting(isDark);

      const neutralRgb = isDark ? '217, 221, 224' : '137, 147, 154';
      const sageHighlightRgb = isDark ? '168, 187, 174' : '96, 121, 106';

      const projected: Array<{ sx: number; sy: number; p: DepthParticle; proximity: number }> = [];

      for (const p of particles) {
        if (animate) {
          if (pointer.active) {
            const dx = p.x - pointer.px;
            const dy = p.y - pointer.py;
            const distSq = dx * dx + dy * dy;
            const r = profile.interactionRadius;
            if (distSq < r * r && distSq > 0.01) {
              const dist = Math.sqrt(distSq);
              const force = ((r - dist) / r) * (0.28 * p.z);
              p.vx += (dx / dist) * force;
              p.vy += (dy / dist) * force;
            }
          }

          p.vx += (p.baseVx - p.vx) * 0.032;
          p.vy += (p.baseVy - p.vy) * 0.032;
          p.x += p.vx;
          p.y += p.vy;

          if (p.x < -16) p.x = width + 16;
          if (p.x > width + 16) p.x = -16;
          if (p.y < -16) p.y = height + 16;
          if (p.y > height + 16) p.y = -16;
        }

        // Depth-scaled 3D parallax offset
        const sx = p.x + pointer.smoothNormX * profile.maxParallax * p.z;
        const sy = p.y + pointer.smoothNormY * profile.maxParallax * p.z;

        let proximity = 0;
        if (pointer.active) {
          const dx = sx - pointer.smoothPx;
          const dy = sy - pointer.smoothPy;
          const dist = Math.sqrt(dx * dx + dy * dy);
          if (dist < profile.interactionRadius) {
            proximity = 1 - dist / profile.interactionRadius;
          }
        }

        projected.push({ sx, sy, p, proximity });
      }

      // Depth-aware constellation links (hero mid/foreground layers)
      if (profile.linkDistance > 0) {
        for (let i = 0; i < projected.length; i += 1) {
          const a = projected[i];
          if (a.p.z < 0.35) continue;
          for (let j = i + 1; j < projected.length; j += 1) {
            const b = projected[j];
            if (Math.abs(a.p.z - b.p.z) > 0.36) continue;
            const dx = a.sx - b.sx;
            const dy = a.sy - b.sy;
            const distSq = dx * dx + dy * dy;
            if (distSq < profile.linkDistance * profile.linkDistance) {
              const dist = Math.sqrt(distSq);
              const avgProx = Math.max(a.proximity, b.proximity);
              const depthFade = (a.p.z + b.p.z) * 0.5;
              const alpha =
                (1 - dist / profile.linkDistance) *
                (0.065 + avgProx * 0.18) *
                depthFade;
              const useHighlight = avgProx > 0.18 || (a.p.isPlatinum && b.p.isPlatinum);
              ctx.beginPath();
              ctx.moveTo(a.sx, a.sy);
              ctx.lineTo(b.sx, b.sy);
              ctx.strokeStyle = `rgba(${useHighlight ? sageHighlightRgb : neutralRgb}, ${alpha.toFixed(3)})`;
              ctx.lineWidth = 0.65;
              ctx.stroke();
            }
          }
        }
      }

      // Render particles sorted softly by depth (far -> near)
      projected.sort((a, b) => a.p.z - b.p.z);
      for (const { sx, sy, p, proximity } of projected) {
        const useHighlight = p.isPlatinum || proximity > 0.24;
        const rgb = useHighlight ? sageHighlightRgb : neutralRgb;
        const finalAlpha = Math.min(0.92, p.alpha + proximity * 0.38);
        const finalRadius = p.radius + proximity * 0.9 * p.z;

        // Subtle bokeh halo on foreground sage nodes
        if (p.z > 0.72 && useHighlight) {
          ctx.beginPath();
          ctx.arc(sx, sy, finalRadius * 2.8, 0, Math.PI * 2);
          ctx.fillStyle = `rgba(${sageHighlightRgb}, ${(finalAlpha * 0.14).toFixed(3)})`;
          ctx.fill();
        }

        ctx.beginPath();
        ctx.arc(sx, sy, finalRadius, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(${rgb}, ${finalAlpha.toFixed(3)})`;
        ctx.fill();
      }
    };

    const tick = () => {
      drawFrame(true);
      animationFrameId = window.requestAnimationFrame(tick);
    };

    const handlePointerMove = (event: PointerEvent) => {
      const rect = canvas.getBoundingClientRect();
      const inside =
        event.clientX >= rect.left &&
        event.clientX <= rect.right &&
        event.clientY >= rect.top &&
        event.clientY <= rect.bottom;

      if (inside && width > 0 && height > 0) {
        const localX = event.clientX - rect.left;
        const localY = event.clientY - rect.top;
        pointer.px = localX;
        pointer.py = localY;
        pointer.normX = (localX / width - 0.5) * 2;
        pointer.normY = (localY / height - 0.5) * 2;
        pointer.active = true;
      } else {
        pointer.active = false;
      }
    };

    const handlePointerLeave = () => {
      pointer.active = false;
    };

    const handleMotionPreferenceChange = (event: MediaQueryListEvent) => {
      prefersReducedMotion = event.matches;
      if (animationFrameId !== null) {
        window.cancelAnimationFrame(animationFrameId);
        animationFrameId = null;
      }
      if (prefersReducedMotion) {
        drawFrame(false);
      } else {
        tick();
      }
    };

    resize();

    const resizeObserver = new ResizeObserver(() => {
      resize();
      if (prefersReducedMotion) {
        drawFrame(false);
      }
    });
    if (canvas.parentElement) {
      resizeObserver.observe(canvas.parentElement);
    }

    window.addEventListener('pointermove', handlePointerMove, { passive: true });
    window.addEventListener('pointerleave', handlePointerLeave);
    motionQuery?.addEventListener?.('change', handleMotionPreferenceChange);

    if (prefersReducedMotion) {
      drawFrame(false);
    } else {
      tick();
    }

    return () => {
      if (animationFrameId !== null) {
        window.cancelAnimationFrame(animationFrameId);
      }
      resizeObserver.disconnect();
      window.removeEventListener('pointermove', handlePointerMove);
      window.removeEventListener('pointerleave', handlePointerLeave);
      motionQuery?.removeEventListener?.('change', handleMotionPreferenceChange);
    };
  }, [theme, variant]);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      className={cn(
        'pointer-events-none absolute inset-0 h-full w-full',
        className
      )}
    />
  );
}

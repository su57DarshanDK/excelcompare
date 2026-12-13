import { useCallback, useRef, useState } from 'react';
import type { MouseEvent, ReactNode } from 'react';
import { cn } from '../../utils/cn';

interface TiltSurfaceProps {
  children: ReactNode;
  className?: string;
  maxTiltDeg?: number;
  liftPx?: number;
  glowColor?: string;
  disabled?: boolean;
}

function canUse3DTilt(): boolean {
  if (typeof window === 'undefined') return false;
  const reducedMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches;
  const finePointer = window.matchMedia?.('(hover: hover) and (pointer: fine)')?.matches ?? true;
  return !reducedMotion && finePointer;
}

export function TiltSurface({
  children,
  className,
  maxTiltDeg = 5.5,
  liftPx = 4,
  glowColor = 'rgba(168, 187, 174, 0.14)',
  disabled = false,
}: TiltSurfaceProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [tilt, setTilt] = useState({
    rotateX: 0,
    rotateY: 0,
    glareX: 50,
    glareY: 50,
    active: false,
  });

  const handleMouseMove = useCallback(
    (event: MouseEvent<HTMLDivElement>) => {
      if (disabled || !canUse3DTilt()) return;
      const el = containerRef.current;
      if (!el) return;

      const rect = el.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) return;

      const relX = (event.clientX - rect.left) / rect.width;
      const relY = (event.clientY - rect.top) / rect.height;

      const rotateY = (relX - 0.5) * (maxTiltDeg * 2);
      const rotateX = (0.5 - relY) * (maxTiltDeg * 2);

      setTilt({
        rotateX,
        rotateY,
        glareX: relX * 100,
        glareY: relY * 100,
        active: true,
      });
    },
    [disabled, maxTiltDeg]
  );

  const handleMouseLeave = useCallback(() => {
    setTilt((prev) =>
      prev.active
        ? { rotateX: 0, rotateY: 0, glareX: 50, glareY: 50, active: false }
        : prev
    );
  }, []);

  const transformStyle = tilt.active
    ? `perspective(1050px) rotateX(${tilt.rotateX.toFixed(2)}deg) rotateY(${tilt.rotateY.toFixed(2)}deg) translate3d(0, -${liftPx}px, 8px)`
    : 'perspective(1050px) rotateX(0deg) rotateY(0deg) translate3d(0, 0, 0)';

  return (
    <div
      ref={containerRef}
      onMouseMove={handleMouseMove}
      onMouseLeave={handleMouseLeave}
      style={{
        transform: transformStyle,
        transformStyle: 'preserve-3d',
      }}
      className={cn(
        'group/tilt relative rounded-2xl transition-transform duration-200 ease-out will-change-transform',
        className
      )}
    >
      {/* Cursor-tracked specular reflection */}
      <div
        aria-hidden="true"
        style={{
          background: `radial-gradient(280px circle at ${tilt.glareX}% ${tilt.glareY}%, ${glowColor}, transparent 70%)`,
          opacity: tilt.active ? 1 : 0,
        }}
        className="pointer-events-none absolute inset-0 z-10 rounded-2xl transition-opacity duration-200"
      />
      {children}
    </div>
  );
}

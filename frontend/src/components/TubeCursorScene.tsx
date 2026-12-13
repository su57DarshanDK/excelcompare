import { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import type { ThemeMode } from '../hooks/useTheme';

interface TubeCursorSceneProps {
  theme?: ThemeMode;
  className?: string;
  onWebGLUnavailable?: () => void;
}

interface TubeSpec {
  id: string;
  radius: number;
  basePoints: ReadonlyArray<readonly [number, number, number]>;
  darkColor: number;
  darkEmissive: number;
  darkEmissiveIntensity: number;
  lightColor: number;
  lightEmissive: number;
  lightEmissiveIntensity: number;
  metalness: number;
  roughness: number;
  opacity: number;
  phaseOffset: number;
  driftAmplitude: number;
  parallaxFactor: number;
  desktopOnly?: boolean;
}

interface ManagedTube {
  spec: TubeSpec;
  geometry: THREE.TubeGeometry;
  material: THREE.MeshStandardMaterial;
  mesh: THREE.Mesh<THREE.TubeGeometry, THREE.MeshStandardMaterial>;
  baseVectors: THREE.Vector3[];
  workingVectors: THREE.Vector3[];
}

const TUBE_SPECS: readonly TubeSpec[] = [
  {
    id: 'platinum-silver-primary',
    radius: 0.15,
    basePoints: [
      [-6.8, -1.65, -1.4],
      [-2.9, -0.35, -0.3],
      [0.6, 0.72, 0.45],
      [3.7, 0.15, 0.2],
      [7.1, 1.55, -1.1],
    ],
    darkColor: 0xd9dde0,
    darkEmissive: 0x303638,
    darkEmissiveIntensity: 0.42,
    lightColor: 0x89939a,
    lightEmissive: 0x303638,
    lightEmissiveIntensity: 0.18,
    metalness: 0.88,
    roughness: 0.15,
    opacity: 0.9,
    phaseOffset: 0.0,
    driftAmplitude: 0.22,
    parallaxFactor: 1.0,
  },
  {
    id: 'sage-reflection-ribbon',
    radius: 0.105,
    basePoints: [
      [-6.6, 1.45, -1.7],
      [-2.5, 0.85, -0.5],
      [1.1, -0.22, 0.32],
      [4.2, -0.95, -0.15],
      [7.2, -0.18, -1.35],
    ],
    darkColor: 0xa8bbae,
    darkEmissive: 0x60796a,
    darkEmissiveIntensity: 0.44,
    lightColor: 0x60796a,
    lightEmissive: 0x43564b,
    lightEmissiveIntensity: 0.18,
    metalness: 0.78,
    roughness: 0.2,
    opacity: 0.78,
    phaseOffset: 1.45,
    driftAmplitude: 0.18,
    parallaxFactor: 0.72,
  },
  {
    id: 'champagne-metallic-ribbon',
    radius: 0.118,
    basePoints: [
      [-6.4, 0.22, -2.0],
      [-2.1, -1.2, -0.85],
      [1.6, -0.55, -0.1],
      [4.5, 0.92, -0.45],
      [7.3, 0.48, -1.8],
    ],
    darkColor: 0xc6ad83,
    darkEmissive: 0x6e5d40,
    darkEmissiveIntensity: 0.36,
    lightColor: 0xb09569,
    lightEmissive: 0x6e5d40,
    lightEmissiveIntensity: 0.16,
    metalness: 0.84,
    roughness: 0.18,
    opacity: 0.72,
    phaseOffset: 2.7,
    driftAmplitude: 0.2,
    parallaxFactor: 0.88,
  },
  {
    id: 'pearl-white-highlight',
    radius: 0.048,
    basePoints: [
      [-6.5, -0.88, -1.05],
      [-2.2, 0.44, 0.25],
      [1.3, 1.18, 0.75],
      [4.3, 0.56, 0.38],
      [6.9, 1.92, -0.75],
    ],
    darkColor: 0xf0eee8,
    darkEmissive: 0xd9dde0,
    darkEmissiveIntensity: 0.55,
    lightColor: 0x60796a,
    lightEmissive: 0xa8bbae,
    lightEmissiveIntensity: 0.2,
    metalness: 0.68,
    roughness: 0.13,
    opacity: 0.68,
    phaseOffset: 0.85,
    driftAmplitude: 0.14,
    parallaxFactor: 1.18,
    desktopOnly: true,
  },
  {
    id: 'steel-silver-fine',
    radius: 0.056,
    basePoints: [
      [-6.2, -2.05, -2.1],
      [-1.8, -1.52, -1.1],
      [2.1, -1.18, -0.35],
      [4.9, -0.38, -0.68],
      [7.2, -1.25, -1.9],
    ],
    darkColor: 0xd9dde0,
    darkEmissive: 0x60796a,
    darkEmissiveIntensity: 0.3,
    lightColor: 0x89939a,
    lightEmissive: 0x60796a,
    lightEmissiveIntensity: 0.12,
    metalness: 0.86,
    roughness: 0.16,
    opacity: 0.54,
    phaseOffset: 3.9,
    driftAmplitude: 0.15,
    parallaxFactor: 0.6,
    desktopOnly: true,
  },
];

/**
 * Verifies genuine WebGL support (safe against canvas 2D stubs in test environments).
 */
export function hasWebGLSupport(): boolean {
  if (typeof window === 'undefined' || typeof document === 'undefined') {
    return false;
  }

  try {
    const probe = document.createElement('canvas');
    const gl = probe.getContext('webgl2') ?? probe.getContext('webgl');
    if (!gl) {
      return false;
    }

    const candidate = gl as Partial<WebGLRenderingContext>;
    return (
      typeof candidate.getParameter === 'function' &&
      typeof candidate.createShader === 'function' &&
      typeof candidate.createProgram === 'function'
    );
  } catch {
    return false;
  }
}

function readDomTheme(): ThemeMode {
  if (typeof document === 'undefined') {
    return 'dark';
  }
  return document.documentElement.classList.contains('dark') ? 'dark' : 'light';
}

function createTubeMesh(
  spec: TubeSpec,
  tubularSegments: number,
  radialSegments: number,
  theme: ThemeMode,
): ManagedTube {
  const baseVectors = spec.basePoints.map(([x, y, z]) => new THREE.Vector3(x, y, z));
  const workingVectors = baseVectors.map((vector) => vector.clone());
  const curve = new THREE.CatmullRomCurve3(workingVectors, false, 'catmullrom', 0.5);
  const geometry = new THREE.TubeGeometry(curve, tubularSegments, spec.radius, radialSegments, false);
  const isDark = theme === 'dark';

  const material = new THREE.MeshStandardMaterial({
    color: isDark ? spec.darkColor : spec.lightColor,
    emissive: isDark ? spec.darkEmissive : spec.lightEmissive,
    emissiveIntensity: isDark ? spec.darkEmissiveIntensity : spec.lightEmissiveIntensity,
    metalness: spec.metalness,
    roughness: spec.roughness,
    transparent: true,
    opacity: isDark ? spec.opacity : spec.opacity * 0.65,
  });

  const mesh = new THREE.Mesh(geometry, material);
  return { spec, geometry, material, mesh, baseVectors, workingVectors };
}

function applyThemeToTubes(tubes: ManagedTube[], theme: ThemeMode): void {
  const isDark = theme === 'dark';
  for (const tube of tubes) {
    const { spec, material } = tube;
    material.color.setHex(isDark ? spec.darkColor : spec.lightColor);
    material.emissive.setHex(isDark ? spec.darkEmissive : spec.lightEmissive);
    material.emissiveIntensity = isDark
      ? spec.darkEmissiveIntensity
      : spec.lightEmissiveIntensity;
    material.opacity = isDark ? spec.opacity : spec.opacity * 0.65;
    material.needsUpdate = true;
  }
}

function disposeManagedTube(tube: ManagedTube): void {
  tube.geometry.dispose();
  tube.material.dispose();
}

export function TubeCursorScene({
  theme,
  className = '',
  onWebGLUnavailable,
}: TubeCursorSceneProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const resolvedTheme = theme ?? readDomTheme();
  const themeRef = useRef<ThemeMode>(resolvedTheme);
  const tubesRef = useRef<ManagedTube[]>([]);
  const [webglReady, setWebglReady] = useState<boolean>(() => hasWebGLSupport());
  const [reducedMotion, setReducedMotion] = useState<boolean>(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') {
      return false;
    }
    return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  });

  useEffect(() => {
    themeRef.current = resolvedTheme;
    if (tubesRef.current.length > 0) {
      applyThemeToTubes(tubesRef.current, resolvedTheme);
    }
  }, [resolvedTheme]);

  useEffect(() => {
    if (theme !== undefined || typeof document === 'undefined' || typeof MutationObserver === 'undefined') {
      return;
    }
    const observer = new MutationObserver(() => {
      const next = readDomTheme();
      themeRef.current = next;
      if (tubesRef.current.length > 0) {
        applyThemeToTubes(tubesRef.current, next);
      }
    });
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
    return () => observer.disconnect();
  }, [theme]);

  useEffect(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') {
      return;
    }
    const media = window.matchMedia('(prefers-reduced-motion: reduce)');
    const onChange = () => setReducedMotion(media.matches);
    media.addEventListener('change', onChange);
    return () => media.removeEventListener('change', onChange);
  }, []);

  useEffect(() => {
    if (!webglReady || !hasWebGLSupport()) {
      setWebglReady(false);
      onWebGLUnavailable?.();
      return;
    }

    const container = containerRef.current;
    if (!container) {
      return;
    }

    const isMobileViewport =
      window.innerWidth < 768 ||
      (typeof window.matchMedia === 'function' && window.matchMedia('(pointer: coarse)').matches);

    const tubularSegments = isMobileViewport ? 48 : 88;
    const radialSegments = isMobileViewport ? 8 : 12;

    let renderer: THREE.WebGLRenderer | null = null;
    let rafId = 0;
    let isDisposed = false;

    try {
      renderer = new THREE.WebGLRenderer({
        alpha: true,
        antialias: !isMobileViewport,
        powerPreference: 'high-performance',
      });
    } catch {
      setWebglReady(false);
      onWebGLUnavailable?.();
      return;
    }

    const maxDpr = isMobileViewport ? 1 : 1.75;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, maxDpr));
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.05;

    const domCanvas = renderer.domElement;
    domCanvas.style.width = '100%';
    domCanvas.style.height = '100%';
    domCanvas.style.display = 'block';
    domCanvas.style.pointerEvents = 'none';
    container.appendChild(domCanvas);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(42, 16 / 9, 0.1, 40);
    camera.position.set(0, 0, 7.6);

    const ambientLight = new THREE.AmbientLight(0xf0eee8, 0.58);
    scene.add(ambientLight);

    const keyLight = new THREE.DirectionalLight(0xf0eee8, 1.55);
    keyLight.position.set(4.5, 4.2, 5.5);
    scene.add(keyLight);

    const rimLight = new THREE.DirectionalLight(0xa8bbae, 1.15);
    rimLight.position.set(-5.2, -3.1, 3.8);
    scene.add(rimLight);

    const cursorLight = new THREE.PointLight(0xf6f2ea, 2.35, 14, 1.45);
    cursorLight.position.set(1.2, 0.3, 3.1);
    scene.add(cursorLight);

    const tubeGroup = new THREE.Group();
    scene.add(tubeGroup);

    const activeSpecs = isMobileViewport
      ? TUBE_SPECS.filter((spec) => !spec.desktopOnly)
      : TUBE_SPECS;

    const managedTubes = activeSpecs.map((spec) => {
      const created = createTubeMesh(spec, tubularSegments, radialSegments, themeRef.current);
      tubeGroup.add(created.mesh);
      return created;
    });
    tubesRef.current = managedTubes;

    const syncSize = () => {
      if (!renderer || isDisposed) {
        return;
      }
      const rect = container.getBoundingClientRect();
      const width = Math.max(1, Math.floor(rect.width));
      const height = Math.max(1, Math.floor(rect.height));
      camera.aspect = width / height;
      camera.updateProjectionMatrix();
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, maxDpr));
      renderer.setSize(width, height, false);
    };

    syncSize();

    const targetPointer = { x: 0, y: 0, active: 0 };
    const currentPointer = { x: 0, y: 0, active: 0 };
    let isInViewport = true;
    let isPageVisible = typeof document !== 'undefined' ? document.visibilityState === 'visible' : true;
    const startTime = performance.now();

    const updateTubeTransforms = (elapsed: number) => {
      for (const tube of managedTubes) {
        const { spec, mesh, material } = tube;
        const drift = elapsed * 0.48 + spec.phaseOffset;

        mesh.position.x = currentPointer.x * 0.14 * spec.parallaxFactor + Math.cos(drift * 0.7) * 0.08;
        mesh.position.y =
          currentPointer.y * 0.12 * spec.parallaxFactor +
          Math.sin(drift) * spec.driftAmplitude;
        mesh.position.z = Math.sin(drift * 0.65) * 0.12;

        mesh.rotation.x = Math.sin(drift * 0.5) * 0.025 - currentPointer.y * 0.03 * spec.parallaxFactor;
        mesh.rotation.y = Math.cos(drift * 0.45) * 0.02 + currentPointer.x * 0.035 * spec.parallaxFactor;
        mesh.rotation.z = Math.sin(drift * 0.4) * 0.018;

        const baseEmissive =
          themeRef.current === 'dark' ? spec.darkEmissiveIntensity : spec.lightEmissiveIntensity;
        material.emissiveIntensity = baseEmissive + currentPointer.active * 0.16;
      }
    };

    const renderFrame = (now: number) => {
      if (!renderer || isDisposed) {
        return;
      }

      const elapsed = (now - startTime) * 0.001;
      currentPointer.x += (targetPointer.x - currentPointer.x) * 0.045;
      currentPointer.y += (targetPointer.y - currentPointer.y) * 0.045;
      currentPointer.active += (targetPointer.active - currentPointer.active) * 0.04;

      tubeGroup.rotation.y = currentPointer.x * 0.085;
      tubeGroup.rotation.x = -currentPointer.y * 0.055;
      tubeGroup.position.x = currentPointer.x * 0.18;
      tubeGroup.position.y = currentPointer.y * 0.12;

      cursorLight.position.x = 1.1 + currentPointer.x * 3.4;
      cursorLight.position.y = 0.2 + currentPointer.y * 1.9;
      const baseIntensity = themeRef.current === 'dark' ? 2.25 : 1.35;
      cursorLight.intensity = baseIntensity + currentPointer.active * 0.85;

      if (!reducedMotion) {
        updateTubeTransforms(elapsed);
      }

      renderer.render(scene, camera);
    };

    // Always draw at least the calm initial composition immediately.
    renderFrame(performance.now());

    const startLoop = () => {
      if (reducedMotion || isDisposed || !isInViewport || !isPageVisible || rafId !== 0) {
        return;
      }
      const tick = (now: number) => {
        if (isDisposed || !isInViewport || !isPageVisible) {
          rafId = 0;
          return;
        }
        renderFrame(now);
        rafId = window.requestAnimationFrame(tick);
      };
      rafId = window.requestAnimationFrame(tick);
    };

    const stopLoop = () => {
      if (rafId !== 0) {
        window.cancelAnimationFrame(rafId);
        rafId = 0;
      }
    };

    const handlePointerMove = (event: PointerEvent) => {
      if (reducedMotion) {
        return;
      }
      const rect = container.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) {
        return;
      }
      const nx = ((event.clientX - rect.left) / rect.width) * 2 - 1;
      const ny = -(((event.clientY - rect.top) / rect.height) * 2 - 1);
      targetPointer.x = Math.max(-1.15, Math.min(1.15, nx));
      targetPointer.y = Math.max(-1.15, Math.min(1.15, ny));
      const inside =
        event.clientX >= rect.left &&
        event.clientX <= rect.right &&
        event.clientY >= rect.top &&
        event.clientY <= rect.bottom;
      targetPointer.active = inside ? 1 : 0.25;
    };

    const handlePointerReset = () => {
      targetPointer.x = 0;
      targetPointer.y = 0;
      targetPointer.active = 0;
    };

    const handleVisibilityChange = () => {
      isPageVisible = document.visibilityState === 'visible';
      if (isPageVisible) {
        startLoop();
      } else {
        stopLoop();
      }
    };

    let intersectionObserver: IntersectionObserver | null = null;
    if (typeof IntersectionObserver !== 'undefined') {
      intersectionObserver = new IntersectionObserver(
        (entries) => {
          const entry = entries[0];
          isInViewport = entry ? entry.isIntersecting : true;
          if (isInViewport) {
            startLoop();
          } else {
            stopLoop();
          }
        },
        { threshold: 0.02 },
      );
      intersectionObserver.observe(container);
    }

    let resizeObserver: ResizeObserver | null = null;
    if (typeof ResizeObserver !== 'undefined') {
      resizeObserver = new ResizeObserver(() => {
        syncSize();
        renderFrame(performance.now());
      });
      resizeObserver.observe(container);
    }

    window.addEventListener('pointermove', handlePointerMove, { passive: true });
    window.addEventListener('blur', handlePointerReset);
    window.addEventListener('resize', syncSize, { passive: true });
    document.addEventListener('visibilitychange', handleVisibilityChange);

    if (!reducedMotion) {
      startLoop();
    }

    return () => {
      isDisposed = true;
      stopLoop();
      window.removeEventListener('pointermove', handlePointerMove);
      window.removeEventListener('blur', handlePointerReset);
      window.removeEventListener('resize', syncSize);
      document.removeEventListener('visibilitychange', handleVisibilityChange);
      intersectionObserver?.disconnect();
      resizeObserver?.disconnect();

      for (const tube of managedTubes) {
        tubeGroup.remove(tube.mesh);
        disposeManagedTube(tube);
      }
      tubesRef.current = [];

      if (renderer) {
        renderer.dispose();
        if (domCanvas.parentElement === container) {
          container.removeChild(domCanvas);
        }
      }
    };
  }, [onWebGLUnavailable, reducedMotion, webglReady]);

  if (!webglReady) {
    return null;
  }

  return (
    <div
      ref={containerRef}
      data-testid="tube-cursor-scene"
      data-reduced-motion={reducedMotion ? 'true' : 'false'}
      aria-hidden="true"
      className={`pointer-events-none select-none ${className}`}
    />
  );
}

export default TubeCursorScene;

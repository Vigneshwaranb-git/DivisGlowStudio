"use client";

/**
 * Decorative 3D hero layer: a slowly turning gold lotus with floating dust. Loaded lazily by hero-scene.tsx, only
 * on capable desktop screens (lib/capability.ts). Procedural geometry only (no model files), no shadows, DPR capped.
 * Renders on demand and pauses when scrolled away or when the tab is hidden.
 */

import { Canvas, invalidate, useFrame } from "@react-three/fiber";
import { useEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import { sceneColors, type SceneColors } from "@/lib/three-theme";

export type Pointer = { x: number; y: number };

/** One teardrop petal, bent forward so the flower looks cup-shaped. */
function petalGeometry(): THREE.BufferGeometry {
  const shape = new THREE.Shape();
  shape.moveTo(0, 0);
  shape.bezierCurveTo(0.34, 0.22, 0.4, 0.78, 0, 1.25);
  shape.bezierCurveTo(-0.4, 0.78, -0.34, 0.22, 0, 0);
  const g = new THREE.ShapeGeometry(shape, 6);
  const pos = g.attributes.position;
  for (let i = 0; i < pos.count; i++) {
    const y = pos.getY(i);
    pos.setZ(i, 0.28 * y * y); // bend
  }
  g.computeVertexNormals();
  return g;
}

const RINGS = [
  { count: 8, tilt: 1.15, scale: 1.0, offset: 0, color: "gold" as const },
  { count: 8, tilt: 0.8, scale: 0.86, offset: Math.PI / 8, color: "goldLight" as const },
  { count: 6, tilt: 0.45, scale: 0.68, offset: 0.2, color: "gold" as const },
];

function Lotus({ colors, pointer, active }: { colors: SceneColors; pointer: React.RefObject<Pointer>; active: React.RefObject<boolean> }) {
  const group = useRef<THREE.Group>(null);
  const geometry = useMemo(petalGeometry, []);
  useEffect(() => () => geometry.dispose(), [geometry]);
  useFrame((_, dt) => {
    const g = group.current;
    if (!g || !active.current) return;
    g.rotation.y += Math.min(dt, 0.05) * 0.18; // slow turn
    const p = pointer.current ?? { x: 0, y: 0 };
    g.rotation.x += (-0.55 + p.y * 0.22 - g.rotation.x) * 0.04; // parallax (eased)
    g.position.x += (2.1 + p.x * 0.25 - g.position.x) * 0.04;
  });
  return (
    <group ref={group} position={[2.1, -0.4, 0]} rotation={[-0.55, 0, 0]} scale={1.05}>
      {RINGS.map((r, ri) =>
        Array.from({ length: r.count }, (_, i) => (
          <group key={`${ri}-${i}`} rotation={[0, r.offset + (i / r.count) * Math.PI * 2, 0]} scale={r.scale}>
            <group rotation={[r.tilt, 0, 0]}>
              <mesh geometry={geometry}>
                <meshStandardMaterial color={colors[r.color]} metalness={0.55} roughness={0.42} side={THREE.DoubleSide} flatShading transparent opacity={0.92} />
              </mesh>
            </group>
          </group>
        )),
      )}
    </group>
  );
}

function Dust({ colors, active }: { colors: SceneColors; active: React.RefObject<boolean> }) {
  const ref = useRef<THREE.Points>(null);
  const positions = useMemo(() => {
    const n = 140;
    const a = new Float32Array(n * 3);
    let seed = 7;
    const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647); // deterministic: same on every load
    for (let i = 0; i < n; i++) {
      a[i * 3] = (rnd() - 0.5) * 11;
      a[i * 3 + 1] = (rnd() - 0.5) * 6;
      a[i * 3 + 2] = (rnd() - 0.5) * 4;
    }
    return a;
  }, []);
  useFrame((state, dt) => {
    const p = ref.current;
    if (!p || !active.current) return;
    p.rotation.y += Math.min(dt, 0.05) * 0.02;
    p.position.y = Math.sin(state.clock.elapsedTime * 0.25) * 0.15; // gentle float
  });
  return (
    <points ref={ref}>
      <bufferGeometry>
        <bufferAttribute attach="attributes-position" args={[positions, 3]} />
      </bufferGeometry>
      <pointsMaterial color={colors.goldLight} size={0.045} sizeAttenuation transparent opacity={0.75} depthWrite={false} />
    </points>
  );
}

/** Calls invalidate() every frame while the hero is on screen and the tab is visible; otherwise nothing renders. */
function Pump({ active }: { active: React.RefObject<boolean> }) {
  useEffect(() => {
    let raf = 0;
    const loop = () => {
      if (active.current) invalidate();
      raf = requestAnimationFrame(loop);
    };
    raf = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(raf);
  }, [active]);
  return null;
}

export default function Hero3D({ pointer, active, onReady }: { pointer: React.RefObject<Pointer>; active: React.RefObject<boolean>; onReady: () => void }) {
  const colors = useMemo(sceneColors, []);
  return (
    <Canvas
      frameloop="demand"
      dpr={[1, 1.5]}
      camera={{ position: [0, 0, 6], fov: 38 }}
      gl={{ antialias: false, alpha: true, powerPreference: "low-power", stencil: false }}
      shadows={false}
      onCreated={onReady}
      aria-hidden
    >
      <ambientLight intensity={1.1} color={colors.blush} />
      <directionalLight position={[3, 4, 5]} intensity={1.6} color={colors.ivory} />
      <Lotus colors={colors} pointer={pointer} active={active} />
      <Dust colors={colors} active={active} />
      <Pump active={active} />
    </Canvas>
  );
}

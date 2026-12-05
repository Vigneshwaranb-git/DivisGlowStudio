"use client";

/**
 * Live silk sheet for the pleating demo: a plane displaced in the vertex shader (soft waves <-> sharp box pleats),
 * shaded with the theme's plum and gold. Lazy-loaded by pleat-demo.tsx on capable desktop screens only. Procedural,
 * no assets, DPR capped, renders on demand and pauses off screen or when the tab is hidden.
 */

import { Canvas, invalidate, useFrame } from "@react-three/fiber";
import { useEffect, useMemo } from "react";
import * as THREE from "three";
import { sceneColors } from "@/lib/three-theme";

const VERTEX = /* glsl */ `
  uniform float uTime;
  uniform float uPleat;
  uniform vec2 uMouse;
  varying vec2 vUv;
  varying float vElevation;
  void main() {
    vUv = uv;
    vec3 pos = position;
    float wave = sin(pos.x * 1.8 + uTime * 0.9) * cos(pos.y * 1.5 + uTime * 0.7) * 0.45;
    float pleats = abs(sin(pos.x * 14.0)) * 0.38;
    float dist = distance(uv, uMouse * 0.5 + 0.5);
    float ripple = sin(dist * 12.0 - uTime * 3.0) * 0.08 * smoothstep(0.6, 0.0, dist);
    float z = mix(wave, pleats, uPleat) + ripple;
    pos.z += z;
    vElevation = z;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(pos, 1.0);
  }
`;

const FRAGMENT = /* glsl */ `
  uniform vec3 uDark;
  uniform vec3 uMid;
  uniform vec3 uGold;
  varying vec2 vUv;
  varying float vElevation;
  void main() {
    float sheen = smoothstep(-0.3, 0.45, vElevation);
    vec3 color = mix(uDark, uMid, sheen);
    float border = smoothstep(0.88, 0.97, vUv.y) + smoothstep(0.12, 0.03, vUv.y);
    float thread = pow(max(0.0, sheen), 3.0) * 0.5 + border * 0.7;
    color = mix(color, uGold, clamp(thread, 0.0, 0.85));
    gl_FragColor = vec4(color, 1.0);
  }
`;

function Silk({ amount, active }: { amount: React.RefObject<number>; active: React.RefObject<boolean> }) {
  const uniforms = useMemo(() => {
    const c = sceneColors();
    return {
      uTime: { value: 0 },
      uPleat: { value: 0 },
      uMouse: { value: new THREE.Vector2(0, 0) },
      uDark: { value: new THREE.Color(c.plumDark) },
      uMid: { value: new THREE.Color(c.plum).lerp(new THREE.Color(c.blush), 0.35) },
      uGold: { value: new THREE.Color(c.gold) },
    };
  }, []);
  useFrame((state, dt) => {
    if (!active.current) return;
    uniforms.uTime.value += Math.min(dt, 0.05);
    uniforms.uPleat.value += ((amount.current ?? 0) - uniforms.uPleat.value) * 0.07; // ease between styles
    uniforms.uMouse.value.set(state.pointer.x, state.pointer.y);
  });
  return (
    <mesh rotation={[-0.25, 0.15, -0.12]} position={[0.2, 0, 0]}>
      <planeGeometry args={[9.5, 5.8, 120, 70]} />
      <shaderMaterial uniforms={uniforms} vertexShader={VERTEX} fragmentShader={FRAGMENT} side={THREE.DoubleSide} />
    </mesh>
  );
}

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

export default function Pleat3D({ amount, active, onReady }: { amount: React.RefObject<number>; active: React.RefObject<boolean>; onReady: () => void }) {
  return (
    <Canvas
      frameloop="demand"
      dpr={[1, 1.5]}
      camera={{ position: [0, 0, 5.5], fov: 45 }}
      gl={{ antialias: false, alpha: false, powerPreference: "low-power", stencil: false }}
      shadows={false}
      onCreated={onReady}
      aria-hidden
    >
      <Silk amount={amount} active={active} />
      <Pump active={active} />
    </Canvas>
  );
}

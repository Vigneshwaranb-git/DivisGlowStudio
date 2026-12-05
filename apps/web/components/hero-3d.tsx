"use client";

/**
 * Decorative hero background: a silk plane that ripples under the cursor and morphs from soft waves to crisp pleats
 * as the visitor scrolls through the hero, with a little gold dust. Plum silk, gold zari (colours come from the theme
 * variables via lib/three-theme.ts). Lazy-loaded by hero-scene.tsx on capable desktop screens only. Procedural, no
 * assets, DPR capped, renders on demand, and cleans up its GPU resources on unmount.
 */

import { Canvas, invalidate, useFrame } from "@react-three/fiber";
import { useEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import { sceneColors, type SceneColors } from "@/lib/three-theme";

export type Pointer = { x: number; y: number };

const VERTEX = /* glsl */ `
  uniform float uTime;
  uniform float uPleat;
  uniform vec2 uMouse;
  varying vec2 vUv;
  varying vec3 vNormal;
  void main() {
    vUv = uv;
    vec3 pos = position;
    float a1 = pos.x * 1.8 + uTime * 0.6;
    float b1 = pos.y * 1.5 + uTime * 0.45;
    float wave = sin(a1) * cos(b1) * 0.45;
    float dwx = cos(a1) * 1.8 * cos(b1) * 0.45;
    float dwy = -sin(a1) * 1.5 * sin(b1) * 0.45;
    float s11 = sin(pos.x * 11.0);
    float pleats = abs(s11) * 0.36;
    float dpx = sign(s11) * cos(pos.x * 11.0) * 11.0 * 0.36;
    float dist = distance(uv, uMouse * 0.5 + 0.5);
    float ripple = sin(dist * 12.0 - uTime * 2.6) * 0.07 * smoothstep(0.5, 0.0, dist);
    pos.z += mix(wave, pleats, uPleat) + ripple;
    // slope of the fabric -> normal, so the fragment shader can light the folds like silk
    vec2 g = vec2(mix(dwx, dpx, uPleat), mix(dwy, 0.0, uPleat));
    vNormal = normalize(vec3(-g.x * 1.0, -g.y * 1.0, 1.0));
    gl_Position = projectionMatrix * modelViewMatrix * vec4(pos, 1.0);
  }
`;

const FRAGMENT = /* glsl */ `
  uniform vec3 uDark;
  uniform vec3 uMid;
  uniform vec3 uGold;
  uniform vec3 uGoldLight;
  varying vec2 vUv;
  varying vec3 vNormal;
  void main() {
    vec3 n = normalize(vNormal);
    vec3 L = normalize(vec3(-0.5, 0.6, 0.7));
    float lit = smoothstep(0.3, 0.98, clamp(dot(n, L), 0.0, 1.0));
    vec3 color = mix(uDark, uMid, lit);
    float spec = pow(clamp(dot(reflect(-L, n), vec3(0.0, 0.0, 1.0)), 0.0, 1.0), 16.0);
    color += uGoldLight * spec * 0.32;               // soft silk sheen on the crests
    float border = smoothstep(0.93, 0.945, vUv.y) - smoothstep(0.945, 0.96, vUv.y)
                 + smoothstep(0.07, 0.055, vUv.y) - smoothstep(0.055, 0.04, vUv.y);
    color = mix(color, uGold, clamp(border * 0.8 + spec * 0.25, 0.0, 0.85));   // zari edges and thread
    gl_FragColor = vec4(color, 1.0);
  }
`;

function Silk({ colors, pointer, progress, active }: { colors: SceneColors; pointer: React.RefObject<Pointer>; progress: React.RefObject<number>; active: React.RefObject<boolean> }) {
  const mesh = useRef<THREE.Mesh>(null);
  const geometry = useMemo(() => new THREE.PlaneGeometry(9.5, 5.8, 80, 50), []);
  const material = useMemo(
    () =>
      new THREE.ShaderMaterial({
        side: THREE.DoubleSide,
        vertexShader: VERTEX,
        fragmentShader: FRAGMENT,
        uniforms: {
          uTime: { value: 0 },
          uPleat: { value: 0 },
          uMouse: { value: new THREE.Vector2(0, 0) },
          uDark: { value: new THREE.Color(colors.plumDark) },
          uMid: { value: new THREE.Color(colors.plum).lerp(new THREE.Color(colors.blush), 0.34) },
          uGold: { value: new THREE.Color(colors.gold) },
          uGoldLight: { value: new THREE.Color(colors.goldLight) },
        },
      }),
    [colors],
  );
  useEffect(
    () => () => {
      geometry.dispose();
      material.dispose();
    },
    [geometry, material],
  );
  useFrame((_, dt) => {
    if (!active.current) return;
    const u = material.uniforms;
    u.uTime.value += Math.min(dt, 0.05);
    const target = 0.12 + 0.88 * THREE.MathUtils.smoothstep(progress.current ?? 0, 0, 0.9); // scroll through the hero: waves -> pleats
    u.uPleat.value += (target - u.uPleat.value) * 0.08;
    const p = pointer.current ?? { x: 0, y: 0 };
    u.uMouse.value.x += (p.x - u.uMouse.value.x) * 0.08;
    u.uMouse.value.y += (-p.y - u.uMouse.value.y) * 0.08;
  });
  return <mesh ref={mesh} geometry={geometry} material={material} rotation={[-0.25, 0.15, -0.12]} position={[0.8, 0, 0]} />;
}

function Dust({ colors, active }: { colors: SceneColors; active: React.RefObject<boolean> }) {
  const ref = useRef<THREE.Points>(null);
  const geometry = useMemo(() => {
    const n = 70;
    const a = new Float32Array(n * 3);
    let seed = 7;
    const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647); // deterministic: same on every load
    for (let i = 0; i < n; i++) {
      a[i * 3] = (rnd() - 0.5) * 11;
      a[i * 3 + 1] = (rnd() - 0.5) * 6;
      a[i * 3 + 2] = (rnd() - 0.2) * 2.5;
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(a, 3));
    return g;
  }, []);
  const material = useMemo(() => new THREE.PointsMaterial({ color: colors.goldLight, size: 0.04, sizeAttenuation: true, transparent: true, opacity: 0.8, depthWrite: false }), [colors]);
  useEffect(
    () => () => {
      geometry.dispose();
      material.dispose();
    },
    [geometry, material],
  );
  useFrame((state, dt) => {
    const p = ref.current;
    if (!p || !active.current) return;
    p.rotation.y += Math.min(dt, 0.05) * 0.03;
    p.position.y = Math.sin(state.clock.elapsedTime * 0.25) * 0.12;
  });
  return <points ref={ref} geometry={geometry} material={material} />;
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

export default function Hero3D({ pointer, progress, active, onReady }: { pointer: React.RefObject<Pointer>; progress: React.RefObject<number>; active: React.RefObject<boolean>; onReady: () => void }) {
  const colors = useMemo(sceneColors, []);
  return (
    <Canvas frameloop="demand" dpr={[1, 1.5]} camera={{ position: [0, 0, 5.5], fov: 45 }} gl={{ antialias: false, alpha: false, powerPreference: "low-power", stencil: false }} shadows={false} onCreated={onReady} aria-hidden>
      <color attach="background" args={[colors.plumDark]} />
      <Silk colors={colors} pointer={pointer} progress={progress} active={active} />
      <Dust colors={colors} active={active} />
      <Pump active={active} />
    </Canvas>
  );
}

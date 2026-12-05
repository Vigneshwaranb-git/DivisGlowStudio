/**
 * Decides whether the decorative 3D hero scene may run, or the still image is shown instead.
 * Pure function (easy to test) plus a thin browser reader. The still image is the default and the LCP element;
 * 3D is only ever an enhancement for capable, desktop-sized screens.
 */

export type Env = {
  enabled: boolean; // NEXT_PUBLIC_ENABLE_3D (anything but "false")
  reducedMotion: boolean;
  saveData: boolean;
  deviceMemory?: number; // GB, Chromium only
  hardwareConcurrency?: number;
  viewportWidth: number;
  coarsePointer: boolean; // touch-first devices
  webgl: boolean;
};

/** Below this width we never run 3D (phones; keeps mobile Lighthouse and battery safe). */
export const MIN_3D_WIDTH = 768;

export type Verdict = { run: true } | { run: false; reason: string };

export function decide3d(e: Env): Verdict {
  if (!e.enabled) return { run: false, reason: "disabled by NEXT_PUBLIC_ENABLE_3D=false" };
  if (e.reducedMotion) return { run: false, reason: "prefers-reduced-motion" };
  if (e.saveData) return { run: false, reason: "Save-Data" };
  if (e.viewportWidth < MIN_3D_WIDTH) return { run: false, reason: "narrow screen" };
  if (e.coarsePointer && e.viewportWidth < 1024) return { run: false, reason: "touch tablet" };
  if (e.deviceMemory !== undefined && e.deviceMemory <= 4) return { run: false, reason: "low memory" };
  if (e.hardwareConcurrency !== undefined && e.hardwareConcurrency <= 4) return { run: false, reason: "few CPU cores" };
  if (!e.webgl) return { run: false, reason: "no WebGL" };
  return { run: true };
}

function hasWebGL(): boolean {
  try {
    const c = document.createElement("canvas");
    return !!(c.getContext("webgl2") || c.getContext("webgl"));
  } catch {
    return false;
  }
}

/** Reads the real browser. Call only on the client, after first paint. */
export function readEnv(): Env {
  const nav = navigator as Navigator & { deviceMemory?: number; connection?: { saveData?: boolean } };
  return {
    enabled: process.env.NEXT_PUBLIC_ENABLE_3D !== "false",
    reducedMotion: window.matchMedia("(prefers-reduced-motion: reduce)").matches,
    saveData: !!nav.connection?.saveData,
    deviceMemory: nav.deviceMemory,
    hardwareConcurrency: nav.hardwareConcurrency,
    viewportWidth: window.innerWidth,
    coarsePointer: window.matchMedia("(pointer: coarse)").matches,
    webgl: hasWebGL(),
  };
}

/** Tilt cards: only with a fine pointer (mouse/trackpad) and without reduced motion. */
export function canTilt(): boolean {
  return window.matchMedia("(hover: hover) and (pointer: fine)").matches && !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

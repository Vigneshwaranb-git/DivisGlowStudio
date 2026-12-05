/** Browser capability checks for the optional depth effects. */

export function canTilt(): boolean {
  return window.matchMedia("(hover: hover) and (pointer: fine)").matches && !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

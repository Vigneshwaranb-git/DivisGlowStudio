/** Colours for the 3D scene come from the Tailwind theme variables in globals.css (no hex values in components). */

export type SceneColors = { gold: string; goldLight: string; blush: string; plum: string; plumDark: string; ivory: string };

const read = (name: string): string => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

export function sceneColors(): SceneColors {
  return {
    gold: read("--color-gold"),
    goldLight: read("--color-gold-light"),
    blush: read("--color-blush"),
    plum: read("--color-plum"),
    plumDark: read("--color-plum-dark"),
    ivory: read("--color-ivory"),
  };
}

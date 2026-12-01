import type { MediaRef } from "./types";

/** What <MediaImage> renders. Built from API media or from a placeholder manifest entry. */
export type MediaView = {
  src: string;
  width: number;
  height: number;
  alt: string;
  blurDataURL?: string;
  isPlaceholder: boolean;
  /** Shown in the sample badge tooltip: who took the photo. */
  credit?: string;
};

/** Largest variant of an API media item (variants are already WebP). */
export function fromApiMedia(m: MediaRef, fallbackAlt = ""): MediaView {
  const widths = Object.keys(m.variants ?? {}).map(Number).sort((a, b) => a - b);
  const best = widths.length ? m.variants![String(widths[widths.length - 1])] : null;
  return {
    src: best?.url ?? m.url,
    width: best?.width ?? m.width ?? 1200,
    height: best?.height ?? m.height ?? 1200,
    alt: m.alt_text ?? fallbackAlt,
    blurDataURL: m.blur_data_url ?? undefined,
    isPlaceholder: m.is_placeholder,
  };
}

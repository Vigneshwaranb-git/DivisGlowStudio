import manifest from "@/public/placeholders/placeholders.json";
import type { MediaView } from "./media";

/**
 * Sample/stock imagery used until the studio supplies its own photos.
 *
 * RULES (enforced by scripts/check-placeholders.mjs, which fails production builds):
 *  - Only lib/slots.ts may call placeholder(). Everything else asks slots.ts for media.
 *  - Every file must be listed in public/placeholders/placeholders.json with source,
 *    photographer and licence.
 */
export type PlaceholderEntry = {
  id: string;
  file: string;
  kind: "image" | "video";
  source: "pexels" | "unsplash";
  sourceUrl: string;
  photographer: string;
  photographerUrl: string | null;
  isPlaceholder?: boolean;
  credit_verified?: boolean;
  bytes?: number;
  durationSeconds?: number;
  note?: string;
  originalFile?: string;
  licence: string;
  licenceUrl: string;
  alt?: string;
  width?: number;
  height?: number;
  blurDataURL?: string;
  gallery?: string;
  poster?: string;
  usedIn?: string[];
};

const entries = manifest as unknown as PlaceholderEntry[];

export function placeholderEntry(id: string): PlaceholderEntry | null {
  return entries.find((e) => e.id === id) ?? null;
}

/** An image slot. Returns null if the file hasn't been fetched yet; callers render a neutral tile. */
export function placeholder(id: string): MediaView | null {
  const e = placeholderEntry(id);
  if (!e || e.kind !== "image" || !e.width || !e.height) return null;
  return {
    src: `/placeholders/${e.file}`,
    width: e.width,
    height: e.height,
    alt: e.alt ?? "Sample image",
    blurDataURL: e.blurDataURL,
    isPlaceholder: true,
    credit: `${e.photographer} / ${e.source === "pexels" ? "Pexels" : "Unsplash"}`,
  };
}

export type VideoView = { src: string; poster: MediaView | null; isPlaceholder: boolean };

export function placeholderVideo(id: string): VideoView | null {
  const e = placeholderEntry(id);
  if (!e || e.kind !== "video") return null;
  return {
    src: `/placeholders/${e.file}`,
    poster: e.poster ? placeholder(e.poster) : null,
    isPlaceholder: true,
  };
}

export function placeholdersInCategory(category: string): MediaView[] {
  return entries
    .filter((e) => e.kind === "image" && e.gallery === category)
    .map((e) => placeholder(e.id))
    .filter((m): m is MediaView => m !== null);
}

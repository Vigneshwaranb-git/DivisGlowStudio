/**
 * The ONLY file allowed to reference placeholder media (see lib/placeholders.ts).
 *
 * Each slot prefers real media (from the API / site settings) and falls back to a sample image.
 * LAUNCH: when the studio's own media is in the admin, delete the `placeholder(...)` fallbacks
 * below. `npm run check:placeholders` (run automatically before production builds) fails while any remain.
 */
import { fromApiMedia, type MediaView } from "./media";
import { placeholder, placeholderVideo, placeholdersInCategory, type VideoView } from "./placeholders";
import type { GalleryItem, Service, SiteSettings } from "./types";

export function heroSlot(settings: SiteSettings): VideoView | null {
  const hero = settings.hero;
  if (hero?.video_url) {
    return {
      src: hero.video_url,
      poster: hero.poster_url
        ? { src: hero.poster_url, width: 1080, height: 1920, alt: "", isPlaceholder: false }
        : null,
      isPlaceholder: false,
    };
  }
  return placeholderVideo("hero-video"); // PLACEHOLDER: replace via site settings hero.video_url
}

export type BeforeAfter = { before: MediaView; after: MediaView; label: string };

export function beforeAfterSlots(items: GalleryItem[]): BeforeAfter[] {
  const real = items
    .filter((i) => i.before)
    .map((i) => ({
      before: fromApiMedia(i.before!, "Before"),
      after: fromApiMedia(i.media, i.look_name ?? "After"),
      label: i.look_name ?? "Look",
    }));
  if (real.length) return real.slice(0, 3);
  const before = placeholder("before-1"); // PLACEHOLDER
  const after = placeholder("after-1"); // PLACEHOLDER
  return before && after ? [{ before, after, label: "Sample look" }] : [];
}

const COVER_BY_CATEGORY: Record<string, string> = {
  bridal: "bridal-1",
  party: "party-1",
  "saree-draping": "saree-draping-1",
  classes: "saree-draping-2",
};

export function serviceCover(s: Pick<Service, "cover_url" | "category" | "name">): MediaView | null {
  if (s.cover_url) {
    return { src: s.cover_url, width: 1200, height: 900, alt: s.name, isPlaceholder: false };
  }
  const id = COVER_BY_CATEGORY[s.category];
  return id ? placeholder(id) : null; // PLACEHOLDER
}

export function classCover(c: { cover_url: string | null; name: string }): MediaView | null {
  if (c.cover_url) return { src: c.cover_url, width: 1200, height: 900, alt: c.name, isPlaceholder: false };
  return placeholder("saree-pleats-1"); // PLACEHOLDER
}

export function galleryItemsOrSamples(items: GalleryItem[]) {
  if (items.length) {
    return items.map((i) => ({
      id: i.id,
      category: i.category,
      caption: i.caption,
      media: fromApiMedia(i.media, i.caption ?? "Gallery image"),
    }));
  }
  // PLACEHOLDER: sample gallery until real items are uploaded
  return ["bridal", "reception", "party", "saree-draping", "behind-the-scenes"].flatMap((cat) =>
    placeholdersInCategory(cat).map((media, n) => ({
      id: `${cat}-${n}`,
      category: cat,
      caption: "Sample image",
      media,
    })),
  );
}

export function aboutImage(): MediaView | null {
  return placeholder("makeup-studio-1"); // PLACEHOLDER
}

export function featureImages() {
  return {
    makeup: placeholder("makeup-application-1"), // PLACEHOLDER
    hair: placeholder("bridal-hair-1"), // PLACEHOLDER
    pleats: placeholder("saree-pleats-1"), // PLACEHOLDER
  };
}

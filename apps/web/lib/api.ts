import { API_BASE, isBuildPhase } from "./env";
import type {
  ClassItem,
  Faq,
  GalleryPage,
  InstagramFeed,
  Service,
  SiteSettings,
  Testimonial,
} from "./types";

/** Cache tags; the backend revalidation webhook invalidates these (spec 5.1). */
export const TAGS = ["services", "classes", "gallery", "testimonials", "faqs", "settings", "instagram"] as const;
export type Tag = (typeof TAGS)[number];

/** ISR safety net if no webhook arrives (seconds). */
export const REVALIDATE_SECONDS = 300;

type Opts<T> = { tag: Tag; fallback: T };

/**
 * Server-side GET with ISR.
 * - During `next build` an unreachable API yields the fallback (so CI can build without a backend).
 * - At runtime a failure THROWS, so ISR keeps serving the last good page instead of replacing it
 *   with an empty one.
 */
export async function apiGet<T>(path: string, { tag, fallback }: Opts<T>): Promise<T> {
  try {
    const res = await fetch(`${API_BASE}${path}`, {
      next: { revalidate: REVALIDATE_SECONDS, tags: [tag] },
    });
    if (!res.ok) throw new Error(`API ${path} responded ${res.status}`);
    return (await res.json()) as T;
  } catch (err) {
    if (isBuildPhase) return fallback;
    throw err;
  }
}

/** Like apiGet but maps 404 to null (unknown slug). */
export async function apiGetOrNull<T>(path: string, tag: Tag): Promise<T | null> {
  try {
    const res = await fetch(`${API_BASE}${path}`, {
      next: { revalidate: REVALIDATE_SECONDS, tags: [tag] },
    });
    if (res.status === 404) return null;
    if (!res.ok) throw new Error(`API ${path} responded ${res.status}`);
    return (await res.json()) as T;
  } catch (err) {
    if (isBuildPhase) return null;
    throw err;
  }
}

export const getServices = () => apiGet<Service[]>("/services", { tag: "services", fallback: [] });
export const getService = (slug: string) =>
  apiGetOrNull<Service>(`/services/${encodeURIComponent(slug)}`, "services");
export const getClasses = () => apiGet<ClassItem[]>("/classes", { tag: "classes", fallback: [] });
export const getClass = (slug: string) =>
  apiGetOrNull<ClassItem>(`/classes/${encodeURIComponent(slug)}`, "classes");
export const getTestimonials = () =>
  apiGet<Testimonial[]>("/testimonials", { tag: "testimonials", fallback: [] });
export const getFaqs = () => apiGet<Faq[]>("/faqs", { tag: "faqs", fallback: [] });
export const getSettings = () =>
  apiGet<SiteSettings>("/settings/public", { tag: "settings", fallback: {} });
/** For site chrome (header/footer): never let a settings failure take every page down. */
export async function getSettingsSafe(): Promise<SiteSettings> {
  try {
    return await getSettings();
  } catch (err) {
    console.error("settings unavailable, rendering without them:", err);
    return {};
  }
}
export const getInstagram = (limit = 6) =>
  apiGet<InstagramFeed>(`/instagram?limit=${limit}`, {
    tag: "instagram",
    fallback: { username: null, items: [] },
  });

export async function getGallery(opts: { category?: string; pageSize?: number; beforeOnly?: boolean } = {}) {
  const q = new URLSearchParams({ page_size: String(opts.pageSize ?? 100) });
  if (opts.category) q.set("category", opts.category);
  if (opts.beforeOnly) q.set("before_only", "true");
  return apiGet<GalleryPage>(`/gallery?${q}`, {
    tag: "gallery",
    fallback: { items: [], total: 0, page: 1, page_size: 100 },
  });
}

/** Every gallery item (follows pagination); used by the image sitemap. */
export async function getAllGalleryItems() {
  const first = await getGallery({ pageSize: 100 });
  const items = [...first.items];
  for (let page = 2; items.length < first.total && page <= 20; page++) {
    const res = await apiGet<GalleryPage>(`/gallery?page_size=100&page=${page}`, {
      tag: "gallery",
      fallback: first,
    });
    if (!res.items.length) break;
    items.push(...res.items);
  }
  return items;
}

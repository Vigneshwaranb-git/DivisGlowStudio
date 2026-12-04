import { unstable_noStore as noStore } from "next/cache";
import { API_BASE, isBuildPhase } from "./env";
import { noTranslations, type Translations } from "./i18n";
import type {
  ClassItem,
  Faq,
  GalleryPage,
  InstagramFeed,
  Service,
  SiteSettings,
  Testimonial,
  LocationPage,
  PostPage,
  PostSummary,
  LocationSummary,
} from "./types";

/** Cache tags; the backend revalidation webhook invalidates these (spec 5.1). */
export const TAGS = ["services", "classes", "gallery", "testimonials", "faqs", "settings", "instagram", "locations", "blog", "translations"] as const;
export type Tag = (typeof TAGS)[number];

/** ISR safety net if no webhook arrives (seconds). */
export const REVALIDATE_SECONDS = 300;

/**
 * Public fetches FAIL SOFT. If the API is down the page still renders (empty sections / friendly
 * message) instead of a 500. At runtime we also opt this render out of caching, so the degraded page is
 * never stored as the ISR copy and the next request tries the API again.
 */
function degrade(path: string, err: unknown): void {
  console.error(`[api] ${path} unavailable, rendering without it:`, err instanceof Error ? err.message : err);
  if (!isBuildPhase) {
    try {
      noStore();
    } catch {
      /* not in a rendering context (e.g. unit tests) */
    }
  }
}

async function getJson<T>(path: string, tag: Tag): Promise<{ ok: true; status: number; data: T } | { ok: false; status: number }> {
  const res = await fetch(`${API_BASE}${path}`, { next: { revalidate: REVALIDATE_SECONDS, tags: [tag] } });
  if (!res.ok) return { ok: false, status: res.status };
  return { ok: true, status: res.status, data: (await res.json()) as T };
}

export async function apiGet<T>(path: string, { tag, fallback }: { tag: Tag; fallback: T }): Promise<T> {
  try {
    const r = await getJson<T>(path, tag);
    if (r.ok) return r.data;
    degrade(path, `HTTP ${r.status}`);
  } catch (err) {
    degrade(path, err);
  }
  return fallback;
}

export type Lookup<T> = { state: "ok"; data: T } | { state: "missing" } | { state: "down" };

/** Detail lookup: distinguishes "doesn't exist" (404) from "can't reach the API right now". */
export async function apiLookup<T>(path: string, tag: Tag): Promise<Lookup<T>> {
  try {
    const r = await getJson<T>(path, tag);
    if (r.ok) return { state: "ok", data: r.data };
    if (r.status === 404) return { state: "missing" };
    degrade(path, `HTTP ${r.status}`);
  } catch (err) {
    degrade(path, err);
  }
  return { state: "down" };
}

export const getServices = () => apiGet<Service[]>("/services", { tag: "services", fallback: [] });
export const getService = (slug: string) => apiLookup<Service>(`/services/${encodeURIComponent(slug)}`, "services");
export const getClasses = () => apiGet<ClassItem[]>("/classes", { tag: "classes", fallback: [] });
export const getClass = (slug: string) => apiLookup<ClassItem>(`/classes/${encodeURIComponent(slug)}`, "classes");
export const getTestimonials = () =>
  apiGet<Testimonial[]>("/testimonials", { tag: "testimonials", fallback: [] });
export const getLocations = () => apiGet<LocationSummary[]>("/locations", { tag: "locations", fallback: [] });
export const getLocation = (slug: string) => apiLookup<LocationPage>(`/locations/${encodeURIComponent(slug)}`, "locations");
export const getPosts = (lang?: "en" | "ta") => apiGet<PostSummary[]>(`/blog${lang ? `?lang=${lang}` : ""}`, { tag: "blog", fallback: [] });
export const getPost = (slug: string) => apiLookup<PostPage>(`/blog/${encodeURIComponent(slug)}`, "blog");
export const getTamil = () => apiGet<Translations>("/translations/ta", { tag: "translations", fallback: noTranslations });
export const getFaqs = () => apiGet<Faq[]>("/faqs", { tag: "faqs", fallback: [] });
export const getSettings = () =>
  apiGet<SiteSettings>("/settings/public", { tag: "settings", fallback: {} });
/** Kept for callers that want the explicit name; settings already fail soft. */
export const getSettingsSafe = getSettings;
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
      fallback: { ...first, items: [] },
    });
    if (!res.items.length) break;
    items.push(...res.items);
  }
  return items;
}

import type { MetadataRoute } from "next";
import { getAllGalleryItems, getClasses, getLocations, getPosts, getServices } from "@/lib/api";
import { postPath } from "@/lib/blog";
import { TAMIL_REVIEWED } from "@/lib/i18n";
import { locationPath } from "@/lib/locations";
import { site } from "@/lib/site";

export const revalidate = 3600;

const STATIC = ["", "/bridal", "/services", "/classes", "/gallery", "/reviews", "/about", "/contact", "/faq"];
const MAX_IMAGES_PER_URL = 1000; // sitemap protocol limit

const abs = (u: string) => (u.startsWith("http") ? u : `${site.url}${u}`);

/** Page sitemap + image sitemap (gallery images listed on /gallery, covers on their own pages). */
export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const [services, classes, gallery, areas, posts] = await Promise.all([getServices(), getClasses(), getAllGalleryItems(), getLocations(), getPosts()]);

  const galleryImages = gallery
    .filter((g) => !g.media.is_placeholder) // never advertise sample images to search engines
    .map((g) => abs(g.media.url))
    .slice(0, MAX_IMAGES_PER_URL);

  const entries: MetadataRoute.Sitemap = STATIC.map((p) => ({
    url: `${site.url}${p}`,
    ...(p === "/gallery" && galleryImages.length > 0 && { images: galleryImages }),
  }));

  for (const s of services.filter((s) => s.category === "bridal")) {
    entries.push({
      url: `${site.url}/bridal/${s.slug}`,
      lastModified: s.updated_at ?? undefined,
      ...(s.cover_url && { images: [abs(s.cover_url)] }),
    });
  }
  for (const c of classes) {
    entries.push({
      url: `${site.url}/classes/${c.slug}`,
      lastModified: c.updated_at ?? undefined,
      ...(c.cover_url && { images: [abs(c.cover_url)] }),
    });
  }
  for (const a of areas) {
    entries.push({ url: `${site.url}${locationPath(a.slug)}`, lastModified: a.updated_at ?? undefined });
  }
  if (TAMIL_REVIEWED) {
    for (const p of ["/ta", "/ta/bridal", "/ta/services", "/ta/classes", "/ta/faq", "/ta/contact"]) entries.push({ url: `${site.url}${p}` });
  }
  if (posts.length > 0) {
    entries.push({ url: `${site.url}/blog` });
    if (posts.some((p) => p.lang === "ta")) entries.push({ url: `${site.url}/ta/blog` });
  }
  for (const p of posts) {
    entries.push({
      url: `${site.url}${postPath(p.slug)}`,
      lastModified: p.updated_at ?? p.published_at ?? undefined,
      ...(p.cover && !p.cover.is_placeholder && { images: [abs(p.cover.url)] }),
    });
  }
  return entries;
}

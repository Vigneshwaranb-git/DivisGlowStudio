import type { MetadataRoute } from "next";
import { bridalPackages, classes } from "@/lib/content";
import { site } from "@/lib/site";

const paths = ["", "/bridal", "/services", "/classes", "/gallery", "/reviews", "/about", "/contact", "/faq"];

export default function sitemap(): MetadataRoute.Sitemap {
  const all = [
    ...paths,
    ...bridalPackages.map((p) => `/bridal/${p.slug}`),
    ...classes.map((c) => `/classes/${c.slug}`),
  ];
  return all.map((p) => ({ url: `${site.url}${p}`, lastModified: new Date() }));
}

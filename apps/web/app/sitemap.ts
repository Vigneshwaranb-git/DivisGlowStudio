import type { MetadataRoute } from "next";
import { site } from "@/lib/site";

const paths = ["", "/bridal", "/services", "/classes", "/gallery", "/reviews", "/about", "/contact", "/faq", "/book"];

export default function sitemap(): MetadataRoute.Sitemap {
  return paths.map((p) => ({ url: `${site.url}${p}`, lastModified: new Date() }));
}

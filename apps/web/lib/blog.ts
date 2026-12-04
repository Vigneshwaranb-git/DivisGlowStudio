import type { PostPage, PostSummary } from "./types";

export const postPath = (slug: string) => `/blog/${slug}`;
export const blogIndexPath = (lang: "en" | "ta") => (lang === "ta" ? "/ta/blog" : "/blog");

/** Words used around the blog, per language. Tamil wording is the interface only; the owner writes the articles. */
export const blogText = {
  en: { title: "Blog", intro: "Bridal makeup, saree draping and wedding-day advice from Divi's Glow Studio.", read: "Read article", min: "min read", empty: "No articles yet. Please check back soon.", other: "தமிழில் படிக்க", home: "Home" },
  ta: { title: "வலைப்பதிவு", intro: "மணப்பெண் ஒப்பனை, புடவை அலங்காரம் மற்றும் திருமண நாள் குறிப்புகள் - திவியின் க்ளோ ஸ்டுடியோவிலிருந்து.", read: "கட்டுரையைப் படிக்க", min: "நிமிட வாசிப்பு", empty: "இன்னும் கட்டுரைகள் இல்லை. விரைவில் வருகிறோம்.", other: "Read in English", home: "முகப்பு" },
} as const;

export function postDescription(p: Pick<PostPage, "excerpt" | "seo_description">): string {
  if (p.seo_description?.trim()) return p.seo_description.trim();
  const flat = p.excerpt.replace(/\s+/g, " ").trim();
  return flat.length <= 155 ? flat : `${flat.slice(0, 152).trimEnd()}...`;
}

/** schema.org BlogPosting. */
export function blogPostingLd(p: PostPage, siteUrl: string, publisher: string, image?: string) {
  return {
    "@context": "https://schema.org",
    "@type": "BlogPosting",
    headline: p.title,
    description: postDescription(p),
    inLanguage: p.lang === "ta" ? "ta-IN" : "en-IN",
    datePublished: p.published_at ?? undefined,
    dateModified: p.updated_at ?? p.published_at ?? undefined,
    mainEntityOfPage: `${siteUrl}${postPath(p.slug)}`,
    author: { "@type": "Person", name: p.author || publisher },
    publisher: { "@type": "Organization", name: publisher },
    ...(image && { image: [image] }),
  };
}

export const byNewest = (a: PostSummary, b: PostSummary) => (b.published_at ?? "").localeCompare(a.published_at ?? "");

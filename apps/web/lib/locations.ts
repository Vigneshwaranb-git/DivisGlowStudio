/** Location landing pages live at /bridal-makeup-<slug> (rewritten to /areas/<slug> in next.config.ts). */

export const locationPath = (slug: string) => `/bridal-makeup-${slug}`;

/** Title for the <title> tag. The layout appends "| Studio name", so keep the page part short (total <= 60). */
export function locationTitle(town: string, seoTitle?: string | null): string {
  return seoTitle?.trim() || `Bridal Makeup Artist in ${town}`;
}

export function locationDescription(town: string, intro: string, seo?: string | null): string {
  if (seo?.trim()) return seo.trim();
  const flat = intro.replace(/\s+/g, " ").trim();
  if (flat.length <= 155) return flat;
  const cut = flat.slice(0, 152);
  return `${cut.slice(0, cut.lastIndexOf(" "))}...`;
}

/** schema.org `areaServed` entry for the town, merged into the studio's LocalBusiness data. */
export function areaServedLd(town: string) {
  return { "@type": "City", name: town, containedInPlace: { "@type": "State", name: "Tamil Nadu" } };
}

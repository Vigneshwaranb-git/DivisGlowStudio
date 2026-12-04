import copy from "./copy-ta.json";

export type CopyKey = keyof typeof copy;

/** Tamil UI wording (draft: see docs/TAMIL_COPY_REVIEW.md, generated from lib/copy-ta.json). */
export const ta = (key: CopyKey): string => copy[key].ta;

/**
 * Set to true once a Tamil speaker has reviewed lib/copy-ta.json and the Tamil text entered in the admin.
 * Until then /ta pages show a "draft" note and are kept out of search engines and the sitemap.
 */
export const TAMIL_REVIEWED = process.env.NEXT_PUBLIC_TAMIL_REVIEWED === "true";

/** Counterpart path in the other language, or null when the page exists only in one language. */
const PAIRS = ["/", "/bridal", "/services", "/classes", "/faq", "/contact", "/blog"];
export function otherLanguagePath(pathname: string): string | null {
  const isTa = pathname === "/ta" || pathname.startsWith("/ta/");
  const base = isTa ? pathname.slice(3) || "/" : pathname;
  const root = base === "/" ? "/" : "/" + base.split("/")[1];
  if (!PAIRS.includes(root) || (base !== root && root !== "/blog")) return null;
  if (isTa) return base;
  return base === "/" ? "/ta" : `/ta${base}`;
}

export type Translations = { service: Record<string, Record<string, string>>; class: Record<string, Record<string, string>>; faq: Record<string, Record<string, string>> };
export const noTranslations: Translations = { service: {}, class: {}, faq: {} };

/** Tamil text for a catalogue item, falling back to the English original. */
export function pick(t: Translations, entity: keyof Translations, id: string, field: string, english: string): string;
export function pick(t: Translations, entity: keyof Translations, id: string, field: string, english: string | null): string | null;
export function pick(t: Translations, entity: keyof Translations, id: string, field: string, english: string | null) {
  return t[entity][id]?.[field] || english;
}


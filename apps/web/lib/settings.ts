import type { Address, SiteSettings } from "./types";

/** Provided by the studio owner. Overridable from site settings (business.social.instagram). */
export const DEFAULT_INSTAGRAM_HANDLE = "divis_glow_studio";

export function instagramHandle(settings: SiteSettings): string {
  return (settings.business?.social?.instagram ?? DEFAULT_INSTAGRAM_HANDLE).replace(/^@/, "");
}

export const instagramUrl = (settings: SiteSettings) => `https://www.instagram.com/${instagramHandle(settings)}/`;

export function socialLinks(settings: SiteSettings): { label: string; url: string }[] {
  const s = settings.business?.social ?? {};
  const links = [{ label: "Instagram", url: instagramUrl(settings) }];
  if (s.facebook) links.push({ label: "Facebook", url: s.facebook });
  if (s.youtube) links.push({ label: "YouTube", url: s.youtube });
  if (s.google_reviews) links.push({ label: "Google reviews", url: s.google_reviews });
  return links;
}

const digits = (v?: string) => (v ?? "").replace(/\D/g, "");

export function phoneNumber(settings: SiteSettings): string {
  return settings.business?.phone ?? process.env.NEXT_PUBLIC_PHONE_NUMBER ?? "";
}

export function whatsappNumber(settings: SiteSettings): string {
  return digits(settings.business?.whatsapp ?? process.env.NEXT_PUBLIC_WHATSAPP_NUMBER);
}

export function whatsappHref(settings: SiteSettings, message: string): string | null {
  const n = whatsappNumber(settings);
  return n ? `https://wa.me/${n}?text=${encodeURIComponent(message)}` : null;
}

export function formatAddress(a?: Address): string {
  if (!a) return "";
  return [a.street, a.locality, a.region, a.postal_code].filter(Boolean).join(", ");
}

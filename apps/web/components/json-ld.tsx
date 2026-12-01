import { site } from "@/lib/site";
import { instagramUrl, phoneNumber, socialLinks } from "@/lib/settings";
import type { SiteSettings } from "@/lib/types";

/** Renders JSON-LD. `<` is escaped so content can never close the script tag. */
export function JsonLd({ data }: { data: Record<string, unknown> }) {
  return (
    <script
      type="application/ld+json"
      dangerouslySetInnerHTML={{ __html: JSON.stringify(data).replace(/</g, "\\u003c") }}
    />
  );
}

const DAY_ORDER = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
const SHORT = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

/** "Mon-Sat" / "Sunday" / "Mon, Wed" -> full schema.org day names. */
export function expandDays(spec: string): string[] {
  const idx = (s: string) => SHORT.findIndex((d) => s.trim().toLowerCase().startsWith(d.toLowerCase()));
  const range = spec.split(/\s*[-–]\s*/);
  if (range.length === 2 && idx(range[0]) >= 0 && idx(range[1]) >= 0) {
    const [a, b] = [idx(range[0]), idx(range[1])];
    const out: string[] = [];
    for (let i = a; ; i = (i + 1) % 7) {
      out.push(DAY_ORDER[i]);
      if (i === b) break;
    }
    return out;
  }
  return spec
    .split(",")
    .map(idx)
    .filter((i) => i >= 0)
    .map((i) => DAY_ORDER[i]);
}

/** Only confirmed details are included (NAP must match Google Business Profile). sameAs includes Instagram. */
export function localBusinessLd(settings: SiteSettings): Record<string, unknown> {
  const b = settings.business ?? {};
  const a = b.address;
  const phone = phoneNumber(settings);
  return {
    "@context": "https://schema.org",
    "@type": "BeautySalon",
    name: site.name,
    url: site.url,
    description: "Bridal makeup, party makeup, saree draping and saree pleating classes in Salem.",
    areaServed: "Salem, Tamil Nadu, India",
    ...(phone && { telephone: phone }),
    ...(b.email && { email: b.email }),
    ...(b.price_range && { priceRange: b.price_range }),
    ...(a && {
      address: {
        "@type": "PostalAddress",
        streetAddress: a.street,
        addressLocality: a.locality,
        addressRegion: a.region,
        postalCode: a.postal_code,
        addressCountry: "IN",
      },
    }),
    ...(b.geo && { geo: { "@type": "GeoCoordinates", latitude: b.geo.lat, longitude: b.geo.lng } }),
    ...(settings.hours?.length && {
      openingHoursSpecification: settings.hours.map((h) => ({
        "@type": "OpeningHoursSpecification",
        dayOfWeek: expandDays(h.days),
        opens: h.opens,
        closes: h.closes,
      })),
    }),
    sameAs: [instagramUrl(settings), ...socialLinks(settings).map((l) => l.url)].filter(
      (u, i, all) => all.indexOf(u) === i,
    ),
  };
}

export function breadcrumbLd(items: { name: string; path: string }[]) {
  return {
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    itemListElement: items.map((it, i) => ({
      "@type": "ListItem",
      position: i + 1,
      name: it.name,
      item: `${site.url}${it.path}`,
    })),
  };
}

export function faqLd(faqs: { q: string; a: string }[]) {
  return {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    mainEntity: faqs.map((f) => ({
      "@type": "Question",
      name: f.q,
      acceptedAnswer: { "@type": "Answer", text: f.a },
    })),
  };
}

/**
 * Content layer for the marketing site.
 *
 * Until the admin API serves content (Phase 3/4), pages read from here. Anything the studio owner
 * has not confirmed is `null` or an empty array, and the UI hides it. Never invent prices, stats,
 * reviews or policies. Fill these in from the owner (spec section 16) or the CMS.
 */

export type Service = {
  slug: string;
  name: string;
  short: string;
  description: string;
  pricePaise: number | null;
  href: string;
  inclusions: string[];
};

export type Faq = { group: string; q: string; a: string };
export type Testimonial = { name: string; rating: number; body: string; service?: string };
export type ClassBatch = { startsAt: string; seatsLeft: number; venue?: string };
export type ClassItem = {
  slug: string;
  name: string;
  summary: string;
  description: string;
  feePaise: number | null;
  duration: string | null;
  syllabus: string[];
  batches: ClassBatch[];
};

// Package names are DRAFT [TBD]: confirm names, contents and prices with the studio owner.
export const bridalPackages: Service[] = [
  {
    slug: "classic-bride",
    name: "Classic Bride",
    short: "Bridal makeup for your big day. Package details coming soon.",
    description:
      "Package contents are being finalised with the studio. Contact us for a personalised quote and to book a bridal trial.",
    pricePaise: null,
    href: "/bridal/classic-bride",
    inclusions: [],
  },
  {
    slug: "signature-bride",
    name: "Signature Bride",
    short: "A fuller bridal experience. Package details coming soon.",
    description:
      "Package contents are being finalised with the studio. Contact us for a personalised quote and to book a bridal trial.",
    pricePaise: null,
    href: "/bridal/signature-bride",
    inclusions: [],
  },
  {
    slug: "luxury-destination-bride",
    name: "Luxury & Destination Bride",
    short: "Bridal artistry for weddings outside Salem. Package details coming soon.",
    description:
      "Package contents are being finalised with the studio. Contact us for a personalised quote and to book a bridal trial.",
    pricePaise: null,
    href: "/bridal/luxury-destination-bride",
    inclusions: [],
  },
];

export const otherServices: Service[] = [
  {
    slug: "party-makeup",
    name: "Party & Occasion Makeup",
    short: "Makeup for bridesmaids, family of the bride and functions.",
    description: "Party and occasion makeup. Details and pricing coming soon.",
    pricePaise: null,
    href: "/services#party-makeup",
    inclusions: [],
  },
  {
    slug: "saree-draping",
    name: "Saree Draping & Pleating",
    short: "Saree draping and pleating for your event.",
    description: "Saree draping and pleating. Details and pricing coming soon.",
    pricePaise: null,
    href: "/services#saree-draping",
    inclusions: [],
  },
];

export const classes: ClassItem[] = [
  {
    slug: "saree-pleating-one-day",
    name: "One-Day Saree Pleating Class",
    summary: "Learn to pleat and drape a saree neatly and confidently in a single day.",
    description:
      "A hands-on one-day class on saree pleating and draping. Syllabus, fee and batch dates will be published here once confirmed.",
    feePaise: null,
    duration: "1 day",
    syllabus: [],
    batches: [],
  },
];

// Fill from the owner; sections hide when empty.
export const testimonials: Testimonial[] = [];
export const faqs: Faq[] = [];
export const stats: { label: string; value: string }[] = [];

export const howItWorks = [
  { title: "Choose", text: "Pick the look or class that suits you." },
  { title: "Book a trial", text: "Share your date and details with us." },
  { title: "Pay advance", text: "Secure your date with a small advance." },
  { title: "Glow", text: "Relax. We take care of the rest on your day." },
];

export function formatPrice(paise: number | null, prefix = "From"): string | null {
  if (paise == null) return null;
  const rupees = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 }).format(paise / 100);
  return `${prefix} ₹${rupees}`;
}

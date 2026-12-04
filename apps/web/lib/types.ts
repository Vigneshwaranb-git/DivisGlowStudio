// Mirrors the public API (apps/api). Replace with generated types (packages/api-types) later.

export type MediaVariant = { url: string; width: number; height: number };
export type MediaRef = {
  id: string;
  kind: "image" | "video";
  url: string;
  width: number | null;
  height: number | null;
  alt_text: string | null;
  blur_data_url: string | null;
  is_placeholder: boolean;
  variants: Record<string, MediaVariant> | null;
};

export type Addon = { id: string; name: string; price_paise: number };
export type Service = {
  id: string;
  name: string;
  slug: string;
  category: string;
  short_desc: string | null;
  description_md: string | null;
  base_price_paise: number | null;
  price_label: string | null;
  duration_minutes: number | null;
  booking_mode: "instant" | "request";
  booking_unit: "day" | "slot";
  advance_percent: number;
  inclusions: string[] | null;
  is_featured: boolean;
  seo_title: string | null;
  seo_description: string | null;
  cover_url: string | null;
  updated_at: string | null;
  addons: Addon[];
};

export type Batch = {
  id: string;
  starts_at: string;
  ends_at: string;
  venue: string | null;
  capacity: number;
  fee_paise: number;
  seats_left: number;
};
export type ClassItem = {
  id: string;
  name: string;
  slug: string;
  summary: string | null;
  description_md: string | null;
  syllabus: string[] | null;
  duration_text: string | null;
  what_to_bring: string[] | null;
  gives_certificate: boolean;
  fee_paise: number;
  seo_title: string | null;
  seo_description: string | null;
  cover_url: string | null;
  updated_at: string | null;
  batches: Batch[];
};

export type GalleryItem = {
  id: string;
  category: string;
  caption: string | null;
  look_name: string | null;
  is_featured: boolean;
  media: MediaRef;
  before: MediaRef | null;
};
export type GalleryPage = { items: GalleryItem[]; total: number; page: number; page_size: number };

export type Testimonial = {
  id: string;
  customer_name: string;
  rating: number;
  body: string;
  service_slug: string | null;
  source: string | null;
  media: MediaRef | null;
};
export type LocationSummary = { slug: string; town: string; updated_at: string | null };
export type LocationPage = LocationSummary & {
  headline: string | null;
  intro: string;
  body: string;
  travel_note: string | null;
  faqs: { q: string; a: string }[];
  seo_title: string | null;
  seo_description: string | null;
};

export type PostSummary = {
  slug: string;
  lang: "en" | "ta";
  title: string;
  excerpt: string;
  author: string | null;
  published_at: string | null;
  updated_at: string | null;
  reading_minutes: number;
  cover: MediaRef | null;
};
export type PostPage = PostSummary & {
  body: string;
  seo_title: string | null;
  seo_description: string | null;
  translation: { slug: string; lang: "en" | "ta" } | null;
};

export type Faq = { id: string; group: string; question: string; answer_md: string };

export type InstagramPost = {
  id: string;
  permalink: string;
  caption: string | null;
  media_type: string;
  posted_at: string | null;
  media: MediaRef;
};
export type InstagramFeed = { username: string | null; items: InstagramPost[] };

export type Address = { street?: string; locality?: string; region?: string; postal_code?: string };
export type SiteSettings = {
  business?: {
    phone?: string;
    whatsapp?: string;
    email?: string;
    address?: Address;
    geo?: { lat: number; lng: number };
    map_url?: string;
    price_range?: string;
    social?: { instagram?: string; facebook?: string; youtube?: string; google_reviews?: string };
  };
  hours?: { days: string; opens: string; closes: string }[];
  stats?: { label: string; value: string }[];
  announcement?: { text: string; href?: string };
  hero?: { headline?: string; subheadline?: string; video_url?: string; poster_url?: string };
};

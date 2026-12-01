import { describe, expect, it } from "vitest";
import { expandDays, localBusinessLd } from "@/components/json-ld";
import { formatRupees, paragraphs, priceFrom } from "@/lib/format";
import { fromApiMedia } from "@/lib/media";
import { DEFAULT_INSTAGRAM_HANDLE, formatAddress, instagramHandle, instagramUrl, socialLinks, whatsappHref } from "@/lib/settings";
import type { MediaRef } from "@/lib/types";

describe("instagram handle", () => {
  it("defaults to divis_glow_studio", () => {
    expect(DEFAULT_INSTAGRAM_HANDLE).toBe("divis_glow_studio");
    expect(instagramHandle({})).toBe("divis_glow_studio");
    expect(instagramUrl({})).toBe("https://www.instagram.com/divis_glow_studio/");
  });

  it("can be overridden from settings and tolerates a leading @", () => {
    expect(instagramHandle({ business: { social: { instagram: "@new_handle" } } })).toBe("new_handle");
  });

  it("is always the first social link", () => {
    const links = socialLinks({ business: { social: { facebook: "https://fb.com/x", youtube: "https://youtube.com/@x" } } });
    expect(links[0]).toEqual({ label: "Instagram", url: "https://www.instagram.com/divis_glow_studio/" });
    expect(links.map((l) => l.label)).toEqual(["Instagram", "Facebook", "YouTube"]);
  });
});

describe("LocalBusiness JSON-LD", () => {
  it("includes Instagram in sameAs even with no settings, and no invented business details", () => {
    const ld = localBusinessLd({});
    expect(ld.sameAs).toEqual(["https://www.instagram.com/divis_glow_studio/"]);
    for (const key of ["telephone", "address", "geo", "openingHoursSpecification", "priceRange", "aggregateRating"]) {
      expect(ld).not.toHaveProperty(key);
    }
  });

  it("adds confirmed details and de-duplicates sameAs", () => {
    const ld = localBusinessLd({
      business: {
        phone: "+910000000000",
        address: { street: "1 Main Rd", locality: "Salem", region: "Tamil Nadu", postal_code: "636001" },
        geo: { lat: 11.65, lng: 78.16 },
        social: { instagram: "divis_glow_studio", facebook: "https://fb.com/x" },
      },
      hours: [{ days: "Mon-Sat", opens: "09:00", closes: "19:00" }],
    }) as {
      telephone: string;
      address: { postalCode: string };
      geo: { latitude: number };
      sameAs: string[];
      openingHoursSpecification: { dayOfWeek: string[] }[];
    };
    expect(ld.telephone).toBe("+910000000000");
    expect(ld.address.postalCode).toBe("636001");
    expect(ld.geo.latitude).toBe(11.65);
    expect(ld.sameAs).toEqual(["https://www.instagram.com/divis_glow_studio/", "https://fb.com/x"]);
    expect(ld.openingHoursSpecification[0].dayOfWeek).toEqual(["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]);
  });

  it("expands day specs", () => {
    expect(expandDays("Sun")).toEqual(["Sunday"]);
    expect(expandDays("Mon, Wed")).toEqual(["Monday", "Wednesday"]);
    expect(expandDays("Fri-Mon")).toEqual(["Friday", "Saturday", "Sunday", "Monday"]);
  });
});

describe("helpers", () => {
  it("formats money from integer paise in Indian grouping", () => {
    expect(formatRupees(1_000_000)).toBe("₹10,000");
    expect(formatRupees(123_456_700)).toBe("₹12,34,567");
    expect(priceFrom(250_000, "Fee")).toBe("Fee ₹2,500");
    expect(priceFrom(null)).toBeNull();
  });

  it("splits text into paragraphs without allowing HTML through", () => {
    expect(paragraphs("a\n\nb\n\n\n c ")).toEqual(["a", "b", "c"]);
    expect(paragraphs(null)).toEqual([]);
  });

  it("builds wa.me links from digits only", () => {
    expect(whatsappHref({ business: { whatsapp: "+91 98765-43210" } }, "Hi there")).toBe("https://wa.me/919876543210?text=Hi%20there");
    expect(whatsappHref({}, "x")).toBeNull();
  });

  it("formats addresses, skipping missing parts", () => {
    expect(formatAddress({ street: "1 Main Rd", region: "Tamil Nadu" })).toBe("1 Main Rd, Tamil Nadu");
    expect(formatAddress(undefined)).toBe("");
  });

  it("uses the largest variant of API media and carries blur + placeholder flags", () => {
    const m: MediaRef = {
      id: "1", kind: "image", url: "https://cdn/x.webp", width: 10, height: 10, alt_text: "Look",
      blur_data_url: "data:image/webp;base64,AA", is_placeholder: true,
      variants: { "480": { url: "u480", width: 480, height: 300 }, "1600": { url: "u1600", width: 1600, height: 1000 } },
    };
    expect(fromApiMedia(m)).toMatchObject({ src: "u1600", width: 1600, height: 1000, alt: "Look", isPlaceholder: true, blurDataURL: "data:image/webp;base64,AA" });
    expect(fromApiMedia({ ...m, variants: null })).toMatchObject({ src: "https://cdn/x.webp", width: 10 });
  });
});

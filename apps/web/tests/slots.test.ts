import { describe, expect, it } from "vitest";
import { beforeAfterSlots, classCover, galleryItemsOrSamples, heroSlot, serviceCover } from "@/lib/slots";
import type { GalleryItem, MediaRef } from "@/lib/types";

const media = (over: Partial<MediaRef> = {}): MediaRef => ({
  id: "m", kind: "image", url: "https://cdn/a.webp", width: 800, height: 1000, alt_text: "a",
  blur_data_url: null, is_placeholder: false, variants: null, ...over,
});
const item = (over: Partial<GalleryItem> = {}): GalleryItem => ({
  id: "g", category: "bridal", caption: "Bride", look_name: "Classic", is_featured: false,
  media: media(), before: null, ...over,
});

describe("slots prefer real media over samples", () => {
  it("hero uses settings.hero.video_url and is not marked as a placeholder", () => {
    const hero = heroSlot({ hero: { video_url: "https://cdn/hero.mp4", poster_url: "https://cdn/p.jpg" } });
    expect(hero).toMatchObject({ src: "https://cdn/hero.mp4", isPlaceholder: false });
    expect(hero?.poster?.isPlaceholder).toBe(false);
  });

  it("service and class covers use the uploaded cover", () => {
    expect(serviceCover({ cover_url: "https://cdn/c.webp", category: "bridal", name: "X" })).toMatchObject({ src: "https://cdn/c.webp", isPlaceholder: false });
    expect(classCover({ cover_url: "https://cdn/c.webp", name: "X" })).toMatchObject({ isPlaceholder: false });
  });

  it("before/after uses real gallery pairs, max three", () => {
    const pairs = Array.from({ length: 5 }, (_, i) => item({ id: `p${i}`, before: media({ id: `b${i}` }), look_name: `Look ${i}` }));
    const slots = beforeAfterSlots([item(), ...pairs]);
    expect(slots).toHaveLength(3);
    expect(slots.every((s) => !s.before.isPlaceholder && !s.after.isPlaceholder)).toBe(true);
  });

  it("gallery maps real items without any sample flag", () => {
    const out = galleryItemsOrSamples([item({ id: "1", caption: "Hello" })]);
    expect(out).toHaveLength(1);
    expect(out[0]).toMatchObject({ id: "1", caption: "Hello" });
    expect(out[0].media.isPlaceholder).toBe(false);
  });
});

describe("with no real media supplied, sample media fills the slots and is always flagged", () => {
  it("hero, before/after, covers and gallery fall back to flagged placeholders", () => {
    const hero = heroSlot({});
    expect(hero?.isPlaceholder).toBe(true);
    expect(hero?.src).toBe("/placeholders/hero-video.mp4");
    expect(hero?.poster?.isPlaceholder).toBe(true);

    const [pair] = beforeAfterSlots([]);
    expect(pair.before.isPlaceholder && pair.after.isPlaceholder).toBe(true);
    expect(pair.before.src).not.toBe(pair.after.src); // two different photos

    const cover = serviceCover({ cover_url: null, category: "bridal", name: "X" });
    expect(cover).toMatchObject({ isPlaceholder: true, src: "/placeholders/bridal-1.jpg" });
    expect(cover?.blurDataURL).toMatch(/^data:image\/webp;base64,/);
    expect(cover?.credit).toMatch(/Pexels/);

    const grid = galleryItemsOrSamples([]);
    expect(grid.length).toBeGreaterThan(5);
    expect(grid.every((g) => g.media.isPlaceholder && g.caption === "Sample image")).toBe(true);
  });

  it("unknown categories simply have no cover", () => {
    expect(serviceCover({ cover_url: null, category: "nonexistent", name: "X" })).toBeNull();
  });
});

import { describe, expect, it } from "vitest";
import { isDarkPath } from "@/lib/theme";

describe("dark or light page body", () => {
  it("is dark on marketing pages, English and Tamil", () => {
    for (const p of ["/", "/ta", "/ta/services", "/bridal", "/bridal/classic", "/services", "/classes", "/classes/pleating", "/gallery", "/reviews", "/about", "/contact", "/faq", "/areas/salem", "/bridal-makeup-salem", "/contact/"]) {
      expect(isDarkPath(p), p).toBe(true);
    }
  });
  it("stays light on booking, payment, student, blog, legal, referral and unknown pages", () => {
    for (const p of ["/book", "/booking/DGS-26-00001", "/learn", "/blog", "/blog/some-post", "/ta/blog", "/refer", "/policies/privacy", "/admin", "/nowhere"]) {
      expect(isDarkPath(p), p).toBe(false);
    }
  });
});

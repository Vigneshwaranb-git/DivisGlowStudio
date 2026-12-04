import { describe, expect, it } from "vitest";
import copy from "@/lib/copy-ta.json";
import { noTranslations, otherLanguagePath, pick } from "@/lib/i18n";

describe("language switch paths", () => {
  it("maps English pages to their Tamil twin and back", () => {
    expect(otherLanguagePath("/")).toBe("/ta");
    expect(otherLanguagePath("/ta")).toBe("/");
    expect(otherLanguagePath("/services")).toBe("/ta/services");
    expect(otherLanguagePath("/ta/classes")).toBe("/classes");
    expect(otherLanguagePath("/blog")).toBe("/ta/blog");
    expect(otherLanguagePath("/ta/blog")).toBe("/blog");
  });
  it("offers no switch where no twin exists", () => {
    for (const p of ["/gallery", "/about", "/book", "/policies/privacy", "/admin", "/bridal/some-package", "/classes/x", "/ta/bridal/x"]) {
      expect(otherLanguagePath(p), p).toBeNull();
    }
  });
});

describe("Tamil copy", () => {
  it("has Tamil script for every string (except the language names)", () => {
    for (const [key, v] of Object.entries(copy)) {
      if (key.startsWith("switch.")) continue;
      expect(/[஀-௿]/.test(v.ta), key).toBe(true);
      expect(v.en.trim().length, key).toBeGreaterThan(0);
      expect(v.ta.includes("[TBD"), key).toBe(false);
    }
  });
  it("falls back to English when there is no Tamil", () => {
    expect(pick(noTranslations, "service", "x", "name", "Bridal")).toBe("Bridal");
    const t = { ...noTranslations, service: { x: { name: "மணப்பெண்" } } };
    expect(pick(t, "service", "x", "name", "Bridal")).toBe("மணப்பெண்");
    expect(pick(t, "service", "x", "short_desc", null)).toBeNull();
  });
});

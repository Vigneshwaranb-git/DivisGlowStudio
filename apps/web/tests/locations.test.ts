import path from "node:path";
import { describe, expect, it } from "vitest";
import { areaServedLd, locationDescription, locationPath, locationTitle } from "@/lib/locations";
import { POLICIES, countTbd, fillTokens } from "@/lib/policies";
// @ts-expect-error plain .mjs script, no types
import { findPolicyTbd } from "../scripts/check-placeholders.mjs";

describe("location pages", () => {
  it("builds the pretty URL, title and description", () => {
    expect(locationPath("namakkal")).toBe("/bridal-makeup-namakkal");
    expect(locationTitle("Namakkal")).toBe("Bridal Makeup Artist in Namakkal");
    expect(locationTitle("Namakkal", "  Custom title ")).toBe("Custom title");
    expect(locationDescription("Erode", "Short intro.")).toBe("Short intro.");
    expect(locationDescription("Erode", "x", "  From SEO field ")).toBe("From SEO field");
  });

  it("keeps long descriptions under 155 characters and ends on a whole word", () => {
    const long = "Bridal makeup for weddings and receptions ".repeat(10);
    const d = locationDescription("Salem", long);
    expect(d.length).toBeLessThanOrEqual(155);
    expect(d.endsWith("...")).toBe(true);
    expect(d.slice(0, -3)).not.toMatch(/\s$/);
  });

  it("describes the area served for structured data", () => {
    expect(areaServedLd("Attur")).toEqual({ "@type": "City", name: "Attur", containedInPlace: { "@type": "State", name: "Tamil Nadu" } });
  });
});

describe("policies", () => {
  it("has the three pages, each with an intro and real sections", () => {
    expect(Object.keys(POLICIES).sort()).toEqual(["cancellation", "privacy", "terms"]);
    for (const p of Object.values(POLICIES)) {
      expect(p.intro.length).toBeGreaterThan(60);
      expect(p.sections.length).toBeGreaterThanOrEqual(6);
      for (const s of p.sections) expect((s.paragraphs?.length ?? 0) + (s.bullets?.length ?? 0)).toBeGreaterThan(0);
    }
  });

  it("covers what the DPDP Act and our own data flows require", () => {
    const text = JSON.stringify(POLICIES.privacy).toLowerCase();
    for (const must of ["razorpay", "withdraw", "erase", "grievance", "data protection board", "cookie settings", "conversions api", "hashed"]) {
      expect(text).toContain(must);
    }
  });

  it("fills the contact tokens, with a graceful fallback", () => {
    expect(fillTokens("Write to {{email}} or {{phone}}", { email: "a@b.in", phone: "+91 1" })).toBe("Write to a@b.in or +91 1");
    expect(fillTokens("{{email}}", {})).toBe("the email address on our Contact page");
    expect(JSON.stringify(POLICIES)).not.toContain("{{studio}}");
  });

  it("flags every unfinished decision so a production build cannot ship them", async () => {
    for (const p of Object.values(POLICIES)) expect(countTbd(p)).toBeGreaterThan(0);
    const found = await findPolicyTbd(path.resolve(__dirname, ".."));
    expect(found.length).toBe(Object.values(POLICIES).reduce((n, p) => n + countTbd(p), 0));
    expect(found[0]).toMatchObject({ file: "lib/policies.ts" });
  });
});

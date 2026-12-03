import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

// Needs the demo data (npm run seed:demo): two published demo towns, Salem and Namakkal.
test("a location page has its own content, structured data, canonical URL and links to the other towns", async ({ page }) => {
  const res = await page.goto("/bridal-makeup-namakkal", { waitUntil: "load" });
  expect(res?.status()).toBe(200);
  await expect(page.getByRole("heading", { level: 1, name: "Bridal makeup artist in Namakkal" })).toBeVisible();
  await expect(page.getByText("Different sample copy, this time pretending to be for Namakkal")).toBeVisible();
  await expect(page.getByRole("link", { name: "Bridal makeup in Salem" }).first()).toHaveAttribute("href", "/bridal-makeup-salem");
  expect(await page.locator('link[rel="canonical"]').getAttribute("href")).toMatch(/\/bridal-makeup-namakkal$/);
  expect(await page.title()).toContain("Bridal Makeup Artist in Namakkal");

  const ld = (await page.locator('script[type="application/ld+json"]').allTextContents()).map((t) => JSON.parse(t));
  const business = ld.find((d) => d["@type"] === "BeautySalon");
  expect(business.areaServed).toMatchObject({ "@type": "City", name: "Namakkal" });
  expect(ld.some((d) => d["@type"] === "BreadcrumbList")).toBe(true);
});

test("each town page is different from the others", async ({ page }) => {
  const text = async (slug: string) => {
    await page.goto(`/bridal-makeup-${slug}`, { waitUntil: "load" });
    return (await page.locator("main").innerText()).replace(/\s+/g, " ");
  };
  const [a, b] = [await text("salem"), await text("namakkal")];
  expect(a).toContain("Salem page");
  expect(b).not.toContain("Salem page");
});

test("the old internal path redirects, unknown towns are 404, and the sitemap lists the pages", async ({ page, request }) => {
  const r = await request.get("/areas/namakkal", { maxRedirects: 0 });
  expect([301, 308]).toContain(r.status());
  expect(r.headers()["location"]).toMatch(/\/bridal-makeup-namakkal$/);
  const missing = await page.goto("/bridal-makeup-nowhere", { waitUntil: "load" });
  expect(missing?.status()).toBe(404);
  const xml = await (await request.get("/sitemap.xml")).text();
  expect(xml).toContain("/bridal-makeup-namakkal");
  expect(xml).toContain("/bridal-makeup-salem");
});

test("the footer lists the areas we serve", async ({ page }) => {
  await page.goto("/", { waitUntil: "load" });
  const nav = page.getByRole("navigation", { name: "Areas we serve" });
  await expect(nav.getByRole("link", { name: "Bridal makeup in Namakkal" })).toHaveAttribute("href", "/bridal-makeup-namakkal");
});

for (const url of ["/policies/privacy", "/policies/terms", "/policies/cancellation"]) {
  test(`policy page ${url} is complete, readable and accessible`, async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto(url, { waitUntil: "load" });
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    expect(await page.getByRole("heading", { level: 2 }).count()).toBeGreaterThanOrEqual(6);
    await expect(page.getByRole("note")).toContainText("highlighted item"); // draft banner while owner decisions remain
    expect(await page.locator("main").innerText()).not.toContain("{{"); // contact tokens were filled
    const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
    expect(violations.filter((v) => v.impact === "serious" || v.impact === "critical")).toEqual([]);
  });
}

test("a location page passes the accessibility check", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/bridal-makeup-salem", { waitUntil: "load" });
  const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(violations.filter((v) => v.impact === "serious" || v.impact === "critical")).toEqual([]);
});

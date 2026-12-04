import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

const PAGES = ["/ta", "/ta/bridal", "/ta/services", "/ta/classes", "/ta/faq", "/ta/contact"];

for (const url of PAGES) {
  test(`Tamil page ${url} is Tamil, marked as a draft, not indexed, and accessible`, async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    const res = await page.goto(url, { waitUntil: "load" });
    expect(res?.status()).toBe(200);
    await expect(page.locator("div[lang=ta]").first()).toBeVisible();
    await expect(page.getByRole("note")).toContainText("மொழிபெயர்ப்பு வரைவு");
    expect(await page.locator('meta[name="robots"]').getAttribute("content")).toContain("noindex");
    expect(await page.locator("main").innerText()).toMatch(/[஀-௿]/);
    const alt = await page.locator('link[rel="alternate"][hreflang]').evaluateAll((els) => els.map((e) => e.getAttribute("hreflang")).sort());
    expect(alt).toEqual(["en-IN", "ta-IN"]);
    await expect(page).toHaveTitle(/.+/);
    const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
    expect(violations.filter((v) => v.impact === "serious" || v.impact === "critical")).toEqual([]);
  });
}

test("the language switch moves between the English and Tamil page", async ({ page }) => {
  await page.goto("/services", { waitUntil: "load" });
  await page.getByRole("link", { name: "தமிழ்", exact: true }).first().click();
  await expect(page).toHaveURL(/\/ta\/services$/);
  await page.getByRole("link", { name: "English", exact: true }).first().click();
  await expect(page).toHaveURL(/\/services$/);
  await page.goto("/gallery", { waitUntil: "load" });
  await expect(page.getByRole("link", { name: "தமிழ்", exact: true })).toHaveCount(0); // no Tamil twin: no switch
});

test("Tamil pages stay out of the sitemap while the copy is a draft", async ({ request }) => {
  const xml = await (await request.get("/sitemap.xml")).text();
  expect(xml).not.toContain("/ta/services");
});

test("the admin Tamil text screen lists services", async ({ browser }) => {
  const { AUTH_FILE } = await import("./global-setup");
  const ctx = await browser.newContext({ storageState: AUTH_FILE });
  const p = await ctx.newPage();
  try {
    await p.goto("/admin/tamil", { waitUntil: "load" });
    await expect(p.getByRole("heading", { name: "Tamil text" })).toBeVisible();
    await expect(p.getByRole("tab", { name: "FAQs" })).toBeVisible();
    await expect(p.getByRole("button", { name: "Edit Tamil" }).first()).toBeVisible();
  } finally {
    await ctx.close();
  }
});

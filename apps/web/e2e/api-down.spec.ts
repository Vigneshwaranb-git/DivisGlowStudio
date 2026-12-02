import { expect, test } from "@playwright/test";

// API is unreachable for this whole run (see playwright.api-down.config.ts).
const PAGES = ["/", "/bridal", "/classes", "/gallery", "/reviews", "/faq", "/contact", "/about", "/book", "/bridal/anything", "/classes/anything"];

for (const url of PAGES) {
  test(`renders without the API: ${url}`, async ({ page }) => {
    const res = await page.goto(url, { waitUntil: "domcontentloaded" });
    expect(res?.status(), `${url} must not be a 5xx`).toBeLessThan(500);
    await expect(page.getByText(/Application error|Internal Server Error/i)).toHaveCount(0);
    await expect(page.locator("h1, h2").first()).toBeVisible();
    await expect(page.getByRole("contentinfo")).toBeVisible(); // footer still there
  });
}

test("home page keeps its hero and calls to action", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText(/bridal makeup/i);
  await expect(page.getByRole("link", { name: /Book Bridal Trial/ })).toBeVisible();
});

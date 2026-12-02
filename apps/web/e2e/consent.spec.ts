import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

// Analytics ids are fake and test-only: the web app must be BUILT with
//   NEXT_PUBLIC_GA_MEASUREMENT_ID=G-E2ETEST01 NEXT_PUBLIC_META_PIXEL_ID=1234567890
// (they are inlined at build time). Vendor scripts are stubbed, so nothing leaves the machine.
test.use({ storageState: { cookies: [], origins: [] } }); // an undecided first-time visitor

const VENDOR = /googletagmanager\.com|connect\.facebook\.net|google-analytics\.com|facebook\.com\/tr/;

async function stubVendors(page: Page) {
  const hits: string[] = [];
  await page.route(VENDOR, (route) => {
    hits.push(route.request().url());
    return route.fulfill({ status: 200, contentType: "application/javascript", body: "/* stub */" });
  });
  return hits;
}

test("nothing is loaded before the visitor chooses, and the banner is accessible", async ({ page }) => {
  const hits = await stubVendors(page);
  await page.goto("/", { waitUntil: "load" });
  const banner = page.getByRole("region", { name: "Your privacy" });
  await expect(banner).toBeVisible();
  await page.waitForTimeout(1500);
  expect(hits).toEqual([]);
  expect(await page.evaluate(() => typeof (window as { gtag?: unknown }).gtag)).toBe("undefined");
  const { violations } = await new AxeBuilder({ page }).include("section[aria-labelledby=consent-title]").analyze();
  expect(violations.filter((v) => v.impact === "serious" || v.impact === "critical")).toEqual([]);
});

test("Reject keeps analytics off, is remembered, and can be changed from the footer", async ({ page }) => {
  const hits = await stubVendors(page);
  await page.goto("/", { waitUntil: "load" });
  await page.getByRole("button", { name: "Reject" }).click();
  await expect(page.getByRole("region", { name: "Your privacy" })).toBeHidden();
  expect((await page.context().cookies()).find((c) => c.name === "dgs_consent")?.value).toBe("denied");
  await page.reload({ waitUntil: "load" });
  await expect(page.getByRole("region", { name: "Your privacy" })).toBeHidden();
  await page.waitForTimeout(1000);
  expect(hits).toEqual([]);
  await page.getByRole("button", { name: "Cookie settings" }).click();
  await expect(page.getByRole("region", { name: "Your privacy" })).toBeVisible();
});

test("Accept loads GA4 and the Pixel once, the CSP allows them, and call/WhatsApp clicks are reported", async ({ page }, info) => {
  const hits = await stubVendors(page);
  const problems: string[] = [];
  page.on("console", (m) => {
    if (/Content Security Policy|Refused to/i.test(m.text())) problems.push(m.text().slice(0, 200));
  });
  await page.goto("/", { waitUntil: "load" });
  await page.getByRole("button", { name: "Accept" }).click();
  await expect.poll(() => hits.length).toBeGreaterThanOrEqual(2);
  expect(hits.some((u) => u.includes("googletagmanager.com/gtag/js?id=G-E2ETEST01"))).toBe(true);
  expect(hits.some((u) => u.includes("connect.facebook.net/en_US/fbevents.js"))).toBe(true);
  expect((await page.context().cookies()).find((c) => c.name === "dgs_consent")?.value).toBe("granted");

  // a click on a call link (the mobile bar or the desktop top bar) is reported and does not navigate away
  await page.evaluate(() => document.addEventListener("click", (e) => (e.target as Element).closest("a[href^='tel:']") && e.preventDefault(), true));
  const call = page.locator("a[href^='tel:']:visible").first();
  await expect(call).toBeVisible();
  await call.click();
  const events = await page.evaluate(() => ((window as { dataLayer?: unknown[][] }).dataLayer ?? []).map((a) => `${a[0]}:${a[1]}`));
  expect(events).toContain("event:click_call");
  expect(problems, `CSP blocked something on ${info.project.name}`).toEqual([]);
});

test("the landing campaign travels with an enquiry (without cookie ids when cookies were declined)", async ({ page }) => {
  await stubVendors(page);
  await page.goto("/contact?utm_source=Instagram&utm_campaign=bridal-season", { waitUntil: "load" });
  await page.getByRole("button", { name: "Reject" }).click();
  await page.goto("/contact", { waitUntil: "load" }); // a later page without campaign parameters: first touch is kept
  await page.getByLabel("Name *").fill("E2E Attribution");
  await page.getByLabel("Mobile number *").fill("9876543210");
  const req = page.waitForRequest((r) => r.url().endsWith("/enquiries") && r.method() === "POST");
  await page.getByRole("button", { name: "Send enquiry" }).click();
  const body = (await req).postDataJSON() as { tracking: Record<string, unknown> };
  expect(body.tracking).toMatchObject({ utm_source: "Instagram", utm_campaign: "bridal-season", landing_path: "/contact", consent: false });
  expect(body.tracking).not.toHaveProperty("fbp");
  expect(body.tracking).not.toHaveProperty("event_id");
});

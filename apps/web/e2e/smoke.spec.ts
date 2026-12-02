import { expect, test, type Page } from "@playwright/test";
import { mkdirSync } from "node:fs";
import path from "node:path";
import { AUTH_FILE } from "./global-setup";

const SHOTS = path.resolve(__dirname, "../../../docs/screenshots");
mkdirSync(SHOTS, { recursive: true });

const PUBLIC = [
  ["home", "/"],
  ["bridal", "/bridal"],
  ["classes", "/classes"],
  ["gallery", "/gallery"],
  ["contact", "/contact"],
  ["booking", "/book"],
] as const;

const ADMIN = [
  ["admin-bookings", "/admin"],
  ["admin-calendar", "/admin/calendar"],
  ["admin-gallery", "/admin/gallery"],
] as const;

async function check(page: Page, project: string, name: string, url: string) {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(`pageerror: ${e.message}`));
  const res = await page.goto(url, { waitUntil: "networkidle" });
  expect(res?.status(), `${url} status`).toBeLessThan(400);
  await expect(page.locator("h1, h2").first()).toBeVisible();
  await expect(page.getByText(/Application error|Internal Server Error/i)).toHaveCount(0);

  // no sideways scrolling on any width
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow, `${url} overflows horizontally by ${overflow}px`).toBeLessThanOrEqual(1);

  // every <img> that is in the DOM loaded
  const broken = await page.evaluate(() => [...document.images].filter((i) => i.complete && i.naturalWidth === 0 && i.currentSrc).map((i) => i.currentSrc));
  expect(broken, `${url} has broken images`).toEqual([]);

  // scroll through the page so reveal-on-scroll sections and lazy images render, then capture from the top
  await page.evaluate(async () => {
    for (let y = 0; y < document.body.scrollHeight; y += 500) {
      window.scrollTo(0, y);
      await new Promise((r) => setTimeout(r, 120));
    }
    window.scrollTo(0, 0);
  });
  await page.waitForFunction(() => [...document.images].every((i) => i.complete), undefined, { timeout: 15_000 }).catch(() => {});
  await page.waitForTimeout(500);
  await page.screenshot({ path: path.join(SHOTS, `${project}-${name}.png`), fullPage: true });
  expect(errors, `${url} JS errors`).toEqual([]);
}

test.describe("public pages", () => {
  for (const [name, url] of PUBLIC) {
    test(name, async ({ page }, info) => {
      await check(page, info.project.name, name, url);
    });
  }

  test("mobile action bar and primary navigation work", async ({ page }, info) => {
    await page.goto("/");
    if (info.project.name === "mobile") {
      const bar = page.locator("div.fixed.inset-x-0.bottom-0"); // the mobile action bar
      await expect(bar.getByRole("link", { name: "Book", exact: true })).toBeVisible();
      await expect(bar.getByRole("link", { name: "Instagram" })).toHaveAttribute("href", /instagram\.com\/divis_glow_studio/);
    } else {
      await expect(page.getByRole("navigation", { name: "Main" })).toBeVisible();
    }
    await page.getByRole("link", { name: /Book Now|Book Bridal Trial/ }).first().click();
    await expect(page).toHaveURL(/\/book/);
  });
});

test.describe("admin", () => {
  test.use({ storageState: AUTH_FILE });
  for (const [name, url] of ADMIN) {
    test(name, async ({ page }, info) => {
      await check(page, info.project.name, name, url);
      await expect(page.getByRole("navigation", { name: "Admin" })).toBeVisible();
    });
  }
});

test("admin login screen (signed out)", async ({ page }, info) => {
  await page.goto("/admin");
  await expect(page).toHaveURL(/\/admin\/login/); // gate redirects when there is no session
  await check(page, info.project.name, "admin-login", "/admin/login");
});

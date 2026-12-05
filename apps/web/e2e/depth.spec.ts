import { expect, test } from "@playwright/test";

// The depth effects that remain: gallery tilt cards and scroll depth.
// There is no WebGL/3D anywhere on the site: a <canvas> must never appear.

test.describe("no 3D anywhere", () => {
  test.setTimeout(90_000);
  for (const url of ["/", "/ta", "/bridal", "/gallery", "/book", "/learn", "/blog", "/refer", "/admin/login"]) {
    test(`no canvas on ${url}`, async ({ page }) => {
      await page.setViewportSize({ width: 1440, height: 900 });
      await page.addInitScript(() => {
        Object.defineProperty(navigator, "hardwareConcurrency", { get: () => 8 });
        Object.defineProperty(navigator, "deviceMemory", { get: () => 8 });
      });
      await page.goto(url, { waitUntil: "load" });
      await page.waitForTimeout(3000);
      await expect(page.locator("canvas")).toHaveCount(0);
    });
  }
});

test("gallery cards tilt toward the cursor with a mouse, and not with reduced motion", async ({ page, isMobile }) => {
  test.skip(isMobile, "tilt is mouse-only: touch devices get plain cards by design");
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/gallery", { waitUntil: "load" });
  const card = page.locator(".tilt-card[data-tilt='on']").first();
  await expect(card).toBeVisible();
  const b = (await card.boundingBox())!;
  await page.mouse.move(b.x + b.width * 0.9, b.y + b.height * 0.1);
  await expect.poll(() => card.evaluate((el) => el.style.getPropertyValue("--ry"))).not.toBe("");
  expect(await card.evaluate((el) => el.style.getPropertyValue("--ry"))).not.toBe("0.00deg");
  await page.mouse.move(0, 0);
  await expect.poll(() => card.evaluate((el) => el.style.getPropertyValue("--ry"))).toBe("0.00deg");

  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.reload({ waitUntil: "load" });
  await expect(page.locator(".tilt-card[data-tilt='on']")).toHaveCount(0);
});

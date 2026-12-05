import { expect, test, type Page } from "@playwright/test";

// The hero silk is the only WebGL canvas on the site (home and Tamil home, capable desktops only).
// Also here: gallery tilt cards.

const capable = (page: Page) =>
  page.addInitScript(() => {
    Object.defineProperty(navigator, "hardwareConcurrency", { get: () => 8 });
    Object.defineProperty(navigator, "deviceMemory", { get: () => 8 });
  });

test.describe("hero silk (the only WebGL canvas on the site)", () => {
  test.setTimeout(90_000);

  for (const url of ["/", "/ta"]) {
    test(`a capable desktop gets the live silk on ${url}: decorative, no errors, real headline`, async ({ page }) => {
      const errors: string[] = [];
      page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
      page.on("pageerror", (e) => errors.push(e.message));
      await page.setViewportSize({ width: 1440, height: 900 });
      await capable(page);
      await page.goto(url, { waitUntil: "load" });
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      const scene = page.locator("[data-hero-3d]");
      await expect(scene.locator("canvas")).toHaveCount(1, { timeout: 25_000 });
      await expect(scene).toHaveAttribute("aria-hidden", "true");
      expect(await scene.evaluate((el) => getComputedStyle(el).pointerEvents)).toBe("none");
      expect(await scene.innerText()).toBe(""); // no text lives in the canvas
      await expect(page.locator("canvas")).toHaveCount(1); // exactly one on the whole page
      await page.mouse.move(700, 400);
      await page.mouse.wheel(0, 500); // scroll through the hero: the silk morphs, nothing breaks
      await page.waitForTimeout(500);
      expect(errors, errors.join("\n")).toEqual([]);
    });
  }

  test("reduced motion, Save-Data-like weak devices and phones get the still silk and no canvas", async ({ page, browser }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.setViewportSize({ width: 1440, height: 900 });
    await capable(page);
    await page.goto("/", { waitUntil: "load" });
    await page.waitForTimeout(5000);
    await expect(page.locator("canvas")).toHaveCount(0);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expect(page.locator("section img").first()).toBeVisible(); // the still silk

    const phone = await browser.newPage({ viewport: { width: 390, height: 844 } });
    await phone.addInitScript(() => {
      Object.defineProperty(navigator, "hardwareConcurrency", { get: () => 8 });
      Object.defineProperty(navigator, "deviceMemory", { get: () => 8 });
    });
    await phone.goto("/", { waitUntil: "load" });
    await phone.waitForTimeout(5000);
    await expect(phone.locator("canvas")).toHaveCount(0);
    await phone.close();

    const weak = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    await weak.addInitScript(() => {
      Object.defineProperty(navigator, "hardwareConcurrency", { get: () => 2 });
      Object.defineProperty(navigator, "deviceMemory", { get: () => 2 });
    });
    await weak.goto("/", { waitUntil: "load" });
    await weak.waitForTimeout(5000);
    await expect(weak.locator("canvas")).toHaveCount(0);
    await weak.close();
  });

  for (const url of ["/bridal", "/services", "/classes", "/gallery", "/contact", "/book", "/booking/DGS-26-00000", "/learn", "/blog", "/refer", "/admin/login"]) {
    test(`no canvas on ${url}`, async ({ page }) => {
      await page.setViewportSize({ width: 1440, height: 900 });
      await capable(page);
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

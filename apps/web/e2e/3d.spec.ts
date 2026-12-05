import { expect, test, type Page } from "@playwright/test";

// The decorative 3D hero. Rules: only on capable desktop screens, never with reduced motion / Save-Data / low power,
// never on booking, payment, admin, student or blog pages, and no console errors.

const capable = (page: Page) =>
  page.addInitScript(() => {
    Object.defineProperty(navigator, "hardwareConcurrency", { get: () => 8 });
    Object.defineProperty(navigator, "deviceMemory", { get: () => 8 });
  });

const SETTLE = 6000; // the scene mounts after load + idle (max 4 s)

test.describe("3D hero", () => {
  test.setTimeout(90_000);

  test("a capable desktop gets the scene, decorative and with no errors; the headline is real HTML", async ({ page }) => {
    const errors: string[] = [];
    page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
    page.on("pageerror", (e) => errors.push(e.message));
    await page.setViewportSize({ width: 1440, height: 900 });
    await capable(page);
    await page.goto("/", { waitUntil: "load" });
    const heroH1 = page.getByRole("heading", { level: 1 });
    await expect(heroH1).toBeVisible();
    await expect(page.locator("[data-hero-3d] canvas")).toHaveCount(1, { timeout: 20_000 });
    const box = page.locator("[data-hero-3d]");
    await expect(box).toHaveAttribute("aria-hidden", "true");
    expect(await box.evaluate((el) => getComputedStyle(el).pointerEvents)).toBe("none");
    expect(await page.locator("[data-hero-3d]").innerText()).toBe(""); // no text lives in the canvas
    await expect(heroH1).toBeVisible();
    expect(await page.locator('script[type="application/ld+json"]').count()).toBeGreaterThan(0);
    expect(errors, errors.join("\n")).toEqual([]);
  });

  test("Tamil home gets the same hero", async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await capable(page);
    await page.goto("/ta", { waitUntil: "load" });
    await expect(page.locator("[data-hero-3d] canvas")).toHaveCount(1, { timeout: 20_000 });
  });

  test("reduced motion: no canvas, the still hero shows", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.setViewportSize({ width: 1440, height: 900 });
    await capable(page);
    await page.goto("/", { waitUntil: "load" });
    await page.waitForTimeout(SETTLE);
    await expect(page.locator("canvas")).toHaveCount(0);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expect(page.locator("section img").first()).toBeVisible(); // the fallback still image
  });

  test("phones and low-power devices get the still image", async ({ page, browser }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await capable(page);
    await page.goto("/", { waitUntil: "load" });
    await page.waitForTimeout(SETTLE);
    await expect(page.locator("canvas")).toHaveCount(0);

    const weak = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    await weak.addInitScript(() => {
      Object.defineProperty(navigator, "hardwareConcurrency", { get: () => 2 });
      Object.defineProperty(navigator, "deviceMemory", { get: () => 2 });
    });
    await weak.goto("/", { waitUntil: "load" });
    await weak.waitForTimeout(SETTLE);
    await expect(weak.locator("canvas")).toHaveCount(0);
    await weak.close();
  });

  for (const url of ["/book", "/booking/DGS-26-00000", "/learn", "/blog", "/refer", "/admin/login"]) {
    test(`no canvas on ${url}`, async ({ page }) => {
      await page.setViewportSize({ width: 1440, height: 900 });
      await capable(page);
      await page.goto(url, { waitUntil: "load" });
      await page.waitForTimeout(SETTLE);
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

test.describe("pleating demo (#pleating-demo)", () => {
  test.setTimeout(90_000);

  test("the buttons work without 3D, say which style is on, and the page has no errors", async ({ page }) => {
    const errors: string[] = [];
    page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
    await page.emulateMedia({ reducedMotion: "reduce" }); // still illustration only
    await page.goto("/#pleating-demo", { waitUntil: "load" });
    const section = page.locator("#pleating-demo");
    await expect(section.getByRole("heading", { name: "See how pleating shapes a saree" })).toBeVisible();
    const group = section.getByRole("group", { name: "Drape style" });
    await expect(group.getByRole("button", { name: "Box pleats" })).toHaveAttribute("aria-pressed", "true");
    await group.getByRole("button", { name: "Loose drape" }).click();
    await expect(group.getByRole("button", { name: "Loose drape" })).toHaveAttribute("aria-pressed", "true");
    await expect(group.getByRole("button", { name: "Box pleats" })).toHaveAttribute("aria-pressed", "false");
    await expect(section.getByText("The silk falls freely in soft waves.")).toBeVisible();
    await group.getByRole("button", { name: "Soft pleats" }).focus();
    await page.keyboard.press("Enter");
    await expect(section.getByText("Even, gentle folds that hold their shape.")).toBeVisible();
    await expect(section.locator("canvas")).toHaveCount(0); // reduced motion: no WebGL
    expect(errors, errors.join("\n")).toEqual([]);
  });

  test("a capable desktop gets the live silk, decorative and without errors", async ({ page }) => {
    const errors: string[] = [];
    page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
    page.on("pageerror", (e) => errors.push(e.message));
    await page.setViewportSize({ width: 1440, height: 900 });
    await capable(page);
    await page.goto("/#pleating-demo", { waitUntil: "load" });
    const live = page.locator("#pleating-demo [data-pleat-3d]");
    await expect(live.locator("canvas")).toHaveCount(1, { timeout: 25_000 });
    await expect(live).toHaveAttribute("aria-hidden", "true");
    await page.getByRole("button", { name: "Box pleats" }).click();
    await page.getByRole("button", { name: "Loose drape" }).click();
    expect(errors, errors.join("\n")).toEqual([]);
  });

  test("phones get the still illustration and the same buttons", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await capable(page);
    await page.goto("/#pleating-demo", { waitUntil: "load" });
    await page.waitForTimeout(SETTLE);
    await expect(page.locator("#pleating-demo canvas")).toHaveCount(0);
    await expect(page.getByRole("button", { name: "Box pleats" })).toBeVisible();
  });

  test("Tamil home has it in Tamil", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto("/ta#pleating-demo", { waitUntil: "load" });
    await expect(page.locator("#pleating-demo div[lang=ta]")).toBeVisible();
    await expect(page.locator("#pleating-demo").getByRole("button", { name: "பெட்டி மடிப்புகள்" })).toBeVisible();
  });
});

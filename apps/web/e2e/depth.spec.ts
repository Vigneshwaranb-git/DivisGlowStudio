import { expect, test } from "@playwright/test";

// The depth effects that remain: the pleating demo section (plain CSS), gallery tilt cards and scroll depth.
// There is no WebGL/3D anywhere on the site: a <canvas> must never appear.

test.describe("pleating demo (#pleating-demo)", () => {
  test.setTimeout(90_000);

  test("the buttons work, say which style is on, and the page has no errors", async ({ page }) => {
    const errors: string[] = [];
    page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
    await page.emulateMedia({ reducedMotion: "reduce" });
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
    expect(errors, errors.join("\n")).toEqual([]);
  });

  test("works the same on a phone", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("/#pleating-demo", { waitUntil: "load" });
    await expect(page.getByRole("button", { name: "Box pleats" })).toBeVisible();
    await page.getByRole("button", { name: "Soft pleats" }).click();
    await expect(page.getByText("Even, gentle folds that hold their shape.")).toBeVisible();
  });

  test("Tamil home has it in Tamil", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto("/ta#pleating-demo", { waitUntil: "load" });
    await expect(page.locator("#pleating-demo div[lang=ta]")).toBeVisible();
    await expect(page.locator("#pleating-demo").getByRole("button", { name: "பெட்டி மடிப்புகள்" })).toBeVisible();
  });
});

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

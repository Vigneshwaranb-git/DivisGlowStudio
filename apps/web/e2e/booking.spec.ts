import { expect, test } from "@playwright/test";

// Spec section 17: book end to end on a phone. Uses the demo "request" package (bridal = request-and-approve),
// which needs no payment, so it runs without Razorpay. Each run creates one pending request in the demo database.
test("book a bridal date (request mode) end to end", async ({ page }, info) => {
  test.setTimeout(120_000);
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/book", { waitUntil: "load" });

  // 1. Choose
  await page.getByRole("button", { name: /\[DEMO\] Bridal Package/ }).click();

  // 2. Date: first available day, moving to the next month when this one has none left
  await expect(page.getByRole("heading", { name: "Pick your date" })).toBeVisible();
  const available = page.locator('button[aria-label$=": available"]');
  for (let i = 0; i < 3; i++) {
    if (await available.first().isVisible({ timeout: 3000 }).catch(() => false)) break;
    await page.getByRole("button", { name: "Next month" }).click();
  }
  await available.first().click();
  await page.getByRole("button", { name: "Continue", exact: true }).click();

  // 3. Details
  await page.getByLabel("Full name *").fill("E2E Test Bride");
  await page.getByLabel("Mobile number *").fill("9876543210");
  await page.getByLabel("Email").fill("e2e@example.com");
  await page.getByRole("button", { name: "Continue", exact: true }).click();

  // 4. Review and send the request
  await expect(page.getByRole("heading", { name: /send request/i })).toBeVisible();
  await page.getByRole("checkbox", { name: /I agree to the/ }).check();
  await page.getByRole("button", { name: "Send request" }).click();

  await expect(page).toHaveURL(/\/booking\/DGS-/);
  await expect(page.getByText("Request received")).toBeVisible();
  await expect(page.getByText(/no payment is needed yet/i)).toBeVisible();
});

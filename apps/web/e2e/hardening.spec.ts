import { createHmac } from "node:crypto";
import { expect, request as pwRequest, test } from "@playwright/test";
import { AUTH_FILE } from "./global-setup";

const API = process.env.E2E_API_URL ?? "http://localhost:8000/api/v1";
const PASSWORD = "e2e-password-123456";

/** RFC 6238 (SHA-1, 6 digits, 30 s), the same algorithm authenticator apps use. */
function totp(secretBase32: string, step: number): string {
  const A = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  let bits = "";
  for (const ch of secretBase32.replace(/=+$/, "").toUpperCase()) bits += A.indexOf(ch).toString(2).padStart(5, "0");
  const key = Buffer.from(Array.from({ length: Math.floor(bits.length / 8) }, (_, i) => parseInt(bits.slice(i * 8, i * 8 + 8), 2)));
  const msg = Buffer.alloc(8);
  msg.writeBigUInt64BE(BigInt(step));
  const h = createHmac("sha1", key).update(msg).digest();
  const o = h[h.length - 1] & 15;
  const n = ((h[o] & 0x7f) << 24) | (h[o + 1] << 16) | (h[o + 2] << 8) | h[o + 3];
  return String(n % 1_000_000).padStart(6, "0");
}
const nowStep = () => Math.floor(Date.now() / 1000 / 30);

test.describe("two-step sign-in", () => {
  test.setTimeout(120_000);

  test("a user turns it on, then needs the authenticator code to sign in", async ({ browser }) => {
    const email = `e2e-2fa-${Date.now()}@example.com`;
    const owner = await pwRequest.newContext({ storageState: AUTH_FILE });
    const created = await owner.post(`${API}/admin/users`, { data: { name: "E2E Two Step", email, role: "staff", password: PASSWORD } });
    expect(created.status()).toBe(201);
    const userId = (await created.json()).id as string;

    try {
      const ctx = await browser.newContext({ storageState: { cookies: [], origins: [] } });
      const p = await ctx.newPage();
      const signIn = async () => {
        for (let attempt = 0; attempt < 2; attempt++) {
          await p.goto("/admin/login", { waitUntil: "load" });
          await p.getByLabel("Email").fill(email);
          await p.getByLabel("Password").fill(PASSWORD);
          await p.getByRole("button", { name: "Sign in" }).click();
          // sign-in is limited to 5 a minute per address, and both projects sign in repeatedly: wait it out once
          // wait for the outcome: signed in, the code step, or an error message
          await p.waitForFunction(() => location.pathname !== "/admin/login" || !!document.querySelector("#code, p[role=alert]"));
          const limited = (await p.locator("p[role=alert]").first().textContent({ timeout: 500 }).catch(() => ""))?.includes("Too many attempts");
          if (!limited) return;
          await p.waitForTimeout(62_000);
        }
      };

      // password only: signed in, then enable two-step on the Security page
      await signIn();
      await expect(p).toHaveURL(/\/admin$/);
      await p.goto("/admin/security", { waitUntil: "load" });
      await p.getByRole("button", { name: "Set up two-step sign-in" }).click();
      const secret = ((await p.getByLabel("Setup key").innerText()) || "").replace(/\s+/g, "");
      expect(secret).toMatch(/^[A-Z2-7]{32}$/);
      await p.getByLabel("6-digit code").fill("000000");
      await p.getByRole("button", { name: "Turn on" }).click();
      await expect(p.locator("p[role=alert]")).toContainText("not valid"); // a wrong code does not turn it on
      await p.getByLabel("6-digit code").fill(totp(secret, nowStep()));
      await p.getByRole("button", { name: "Turn on" }).click();
      await expect(p.getByRole("list", { name: "Recovery codes" }).getByRole("listitem")).toHaveCount(8);
      await p.getByRole("button", { name: "I have saved them" }).click();
      await expect(p.getByText("Two-step sign-in is on")).toBeVisible();

      // signed out: the password alone no longer opens the admin
      await ctx.clearCookies();
      await signIn();
      await expect(p.getByLabel("Authenticator code")).toBeVisible();
      await p.goto("/admin", { waitUntil: "load" });
      await expect(p).toHaveURL(/\/admin\/login/); // still signed out
      await signIn();
      await p.getByLabel("Authenticator code").fill("123456");
      await p.getByRole("button", { name: "Verify" }).click();
      await expect(p.locator("p[role=alert]")).toContainText("not valid");
      await p.getByLabel("Authenticator code").fill(totp(secret, nowStep() + 1)); // a fresh step: the enable code is spent
      await p.getByRole("button", { name: "Verify" }).click();
      await expect(p).toHaveURL(/\/admin$/);
      await ctx.close();
    } finally {
      await owner.post(`${API}/admin/users/${userId}/2fa/reset`);
      await owner.patch(`${API}/admin/users/${userId}`, { data: { is_active: false } });
      await owner.dispose();
    }
  });
});

test.describe("enquiry to booking", () => {
  test.use({ storageState: AUTH_FILE });
  test.setTimeout(120_000);

  test("the owner creates a booking from an enquiry", async ({ page, request }) => {
    const name = `E2E Convert ${Date.now()}`;
    const made = await request.post(`${API}/enquiries`, { data: { name, phone: "9876543210", message: "Please book my wedding date" } });
    expect([200, 201]).toContain(made.status());

    await page.goto("/admin/enquiries", { waitUntil: "load" });
    const row = page.getByRole("row").filter({ hasText: name });
    await expect(row).toBeVisible();
    await row.getByRole("button", { name: "Create booking" }).click();

    const dialog = page.getByRole("dialog");
    await expect(dialog.getByRole("heading", { name: `Create a booking for ${name}` })).toBeVisible();
    await dialog.getByLabel("Service").selectOption({ label: "[DEMO] Bridal Package (request)" });
    const day = 1 + Math.floor(Math.random() * 27);
    const month = 1 + Math.floor(Math.random() * 12);
    const year = 2034 + Math.floor(Math.random() * 60); // far-future and random, so earlier runs never block the date
    await dialog.getByLabel("Event date").fill(`${year}-${String(month).padStart(2, "0")}-${String(day).padStart(2, "0")}`);
    await dialog.getByRole("button", { name: "Create booking" }).click();

    await expect(page.getByRole("dialog").getByText(/Reference DGS-/)).toBeVisible();
    await page.getByRole("button", { name: "OK", exact: true }).click();
    await expect(page.getByRole("row").filter({ hasText: name })).toContainText("converted");
  });
});

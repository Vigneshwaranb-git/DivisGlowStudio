import { request } from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";
import path from "node:path";

export const AUTH_FILE = path.join(__dirname, ".auth", "admin.json");
/** Public-page tests run as a visitor who already declined cookies, so the consent banner never gets in their way. */
export const CONSENT_FILE = path.join(__dirname, ".auth", "consent-declined.json");
const API = process.env.E2E_API_URL ?? "http://localhost:8000/api/v1";

/** Log in once (the login endpoint is rate limited) and reuse the cookies for every admin test. */
export default async function globalSetup() {
  mkdirSync(path.dirname(AUTH_FILE), { recursive: true });
  writeFileSync(
    CONSENT_FILE,
    JSON.stringify({
      cookies: [{ name: "dgs_consent", value: "denied", domain: "localhost", path: "/", expires: -1, httpOnly: false, secure: false, sameSite: "Lax" }],
      origins: [],
    }),
  );
  const ctx = await request.newContext();
  const res = await ctx.post(`${API}/admin/auth/login`, {
    data: {
      email: process.env.E2E_ADMIN_EMAIL ?? "owner@example.com",
      password: process.env.E2E_ADMIN_PASSWORD ?? "dev-owner-password-123",
    },
  });
  if (!res.ok()) throw new Error(`Admin login failed (${res.status()}). Is the API running with demo data? See docs/QA.md`);
  await ctx.storageState({ path: AUTH_FILE });
  await ctx.dispose();
}

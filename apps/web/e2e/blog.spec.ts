import AxeBuilder from "@axe-core/playwright";
import { expect, request as pwRequest, test } from "@playwright/test";
import { AUTH_FILE } from "./global-setup";

const API = process.env.E2E_API_URL ?? "http://localhost:8000/api/v1";
const WEB = "http://localhost:3200";
const EN = `<script>alert(1)</script> A bridal trial is the best way to settle every detail before the wedding. We talk about the saree and jewellery you will wear, the hairstyle you want, and how the morning will run on the day itself.

## What to bring

- Photos of looks you like
- Your blouse and jewellery

Bring photographs of looks you like and tell us about **any skin sensitivities**, so we can plan products that suit you and last through a long ceremony. Read more on [our bridal page](/bridal). Most brides book the trial a few weeks before the date.`;
const TA = "திருமணத்திற்கு முன் ஒப்பனை சோதனை செய்வது மிகவும் முக்கியம். நீங்கள் அணியும் புடவை, நகைகள் மற்றும் சிகை அலங்காரம் பற்றி முன்கூட்டியே பேசி முடிவு செய்யலாம். உங்களுக்குப் பிடித்த தோற்றங்களின் புகைப்படங்களைக் கொண்டு வாருங்கள், தோல் உணர்திறன் இருந்தால் எங்களிடம் சொல்லுங்கள். பெரும்பாலான மணப்பெண்கள் திருமண தேதிக்கு சில வாரங்களுக்கு முன்பே இந்த சோதனையை முன்பதிவு செய்கிறார்கள். இதனால் திருமண நாளில் எந்த அவசரமும் இல்லாமல் அமைதியாக ஒப்பனை செய்ய முடியும்.";

test.describe("blog in English and Tamil", () => {
  test.setTimeout(120_000);
  const stamp = Date.now();
  const enSlug = `e2e-trial-${stamp}`;
  const taSlug = `e2e-trial-ta-${stamp}`;
  const ids: string[] = [];

  test("publishing a post and its Tamil twin shows both, linked, with structured data and in the sitemap", async ({ page, request }) => {
    const owner = await pwRequest.newContext({ storageState: AUTH_FILE });
    try {
      const mk = async (data: object) => {
        const r = await owner.post(`${API}/admin/blog`, { data });
        expect(r.status(), await r.text()).toBe(201);
        ids.push((await r.json()).id);
        return r;
      };
      await mk({ slug: taSlug, lang: "ta", title: "திருமண ஒப்பனை சோதனை வழிகாட்டி", excerpt: "திருமண ஒப்பனை சோதனைக்கு முன் என்ன கொண்டு வர வேண்டும் என்பதற்கான வழிகாட்டி.", body: TA, translation_slug: undefined, is_published: true });
      await mk({ slug: enSlug, lang: "en", title: "How to prepare for a bridal trial", excerpt: "What to bring and what to decide before your bridal makeup trial.", body: EN, translation_slug: taSlug, author: "Divi", is_published: true });
      const put = await owner.put(`${API}/admin/blog/${ids[0]}`, { data: { slug: taSlug, lang: "ta", title: "திருமண ஒப்பனை சோதனை வழிகாட்டி", excerpt: "திருமண ஒப்பனை சோதனைக்கு முன் என்ன கொண்டு வர வேண்டும் என்பதற்கான வழிகாட்டி.", body: TA, translation_slug: enSlug, is_published: true } });
      expect(put.status(), await put.text()).toBe(200);
      await request.post(`${WEB}/api/revalidate`, { headers: { "x-revalidate-secret": "e2e-revalidate-secret" }, data: { tags: ["blog"] } });

      // English article: content, safe rendering, language link, JSON-LD, hreflang
      await page.emulateMedia({ reducedMotion: "reduce" });
      await page.goto(`/blog/${enSlug}`, { waitUntil: "load" });
      await expect(page).toHaveTitle(/How to prepare for a bridal trial/);
      await expect(page.getByRole("heading", { level: 1, name: "How to prepare for a bridal trial" })).toBeVisible();
      await expect(page.getByRole("heading", { level: 2, name: "What to bring" })).toBeVisible();
      await expect(page.getByRole("listitem").filter({ hasText: "Photos of looks you like" })).toBeVisible();
      await expect(page.getByRole("link", { name: "our bridal page" })).toHaveAttribute("href", "/bridal");
      expect(await page.locator("article").innerText()).toContain("<script>alert(1)</script>"); // shown as text, never run
      const ld = (await page.locator('script[type="application/ld+json"]').allTextContents()).map((t) => JSON.parse(t));
      const posting = ld.find((d) => d["@type"] === "BlogPosting");
      expect(posting).toMatchObject({ headline: "How to prepare for a bridal trial", inLanguage: "en-IN" });
      const alt = await page.locator('link[rel="alternate"][hreflang]').evaluateAll((els) => els.map((e) => [e.getAttribute("hreflang"), e.getAttribute("href")]));
      expect(alt.map((a) => a[0]).sort()).toEqual(["en-IN", "ta-IN"]);
      const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
      expect(violations.filter((v) => v.impact === "serious" || v.impact === "critical")).toEqual([]);

      // switch to the Tamil twin
      await page.getByRole("link", { name: "தமிழில் படிக்க" }).click();
      await expect(page).toHaveURL(new RegExp(`/blog/${taSlug}$`));
      await expect(page.locator("div[lang=ta]").first()).toBeVisible();
      await expect(page).toHaveTitle(/திருமண ஒப்பனை/);
      await expect(page.getByRole("heading", { level: 1 })).toContainText("திருமண ஒப்பனை");
      expect(await page.locator("main").evaluate((el) => getComputedStyle(el.querySelector("div[lang=ta] h1")!).fontFamily)).toMatch(/Noto Sans Tamil/);
      const ta = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
      expect(ta.violations.filter((v) => v.impact === "serious" || v.impact === "critical")).toEqual([]);

      // listings are per language
      await page.goto("/blog", { waitUntil: "load" });
      await expect(page.getByRole("link", { name: "Read article" }).first()).toBeVisible();
      expect(await page.locator("main").innerText()).toContain("How to prepare for a bridal trial");
      expect(await page.locator("main").innerText()).not.toContain("திருமண ஒப்பனை சோதனை வழிகாட்டி");
      await page.goto("/ta/blog", { waitUntil: "load" });
      await expect(page.getByRole("heading", { level: 1, name: "வலைப்பதிவு" })).toBeVisible();
      expect(await page.locator("main").innerText()).toContain("திருமண ஒப்பனை சோதனை வழிகாட்டி");

      // sitemap
      const xml = await (await request.get("/sitemap.xml")).text();
      expect(xml).toContain(`/blog/${enSlug}`);
      expect(xml).toContain(`/blog/${taSlug}`);
      expect(xml).toContain("/ta/blog");
    } finally {
      for (const id of ids) await owner.delete(`${API}/admin/blog/${id}`);
      await owner.dispose();
      await request.post(`${WEB}/api/revalidate`, { headers: { "x-revalidate-secret": "e2e-revalidate-secret" }, data: { tags: ["blog"] } });
    }
  });

  test("an unknown or unpublished article is a 404", async ({ page }) => {
    const res = await page.goto("/blog/does-not-exist-anywhere", { waitUntil: "load" });
    expect(res?.status()).toBe(404);
  });

  test("the admin blog screen opens the new-post form with a language choice", async ({ browser }) => {
    const ctx = await browser.newContext({ storageState: AUTH_FILE });
    const p = await ctx.newPage();
    try {
      await p.goto("/admin/blog", { waitUntil: "load" });
      await expect(p.getByRole("heading", { name: "Blog" })).toBeVisible();
      await p.getByRole("button", { name: "Add post" }).click();
      const d = p.getByRole("dialog");
      await expect(d.locator("#f-lang")).toHaveValue("en");
      await expect(d.locator("#f-body")).toBeVisible();
      await expect(d.getByRole("checkbox", { name: "Live on the site" })).not.toBeChecked();
    } finally {
      await ctx.close();
    }
  });
});

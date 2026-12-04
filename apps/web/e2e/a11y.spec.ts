import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

// Spec section 17: axe checks on every public page. Fails on serious/critical WCAG 2.x A/AA issues.
const PAGES = ["/", "/bridal", "/services", "/classes", "/gallery", "/reviews", "/faq", "/about", "/contact", "/book", "/learn", "/refer", "/blog"];

for (const url of PAGES) {
  test(`axe: ${url}`, async ({ page }) => {
    const csp: string[] = [];
    page.on("console", (m) => {
      if (/Content Security Policy|Refused to/i.test(m.text())) csp.push(m.text().slice(0, 200));
    });
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto(url, { waitUntil: "load" });
    await page.waitForTimeout(1000);
    const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
    const blocking = violations.filter((v) => v.impact === "serious" || v.impact === "critical");
    expect(
      blocking.map((v) => `${v.id} (${v.impact}): ${v.nodes.length} node(s), e.g. ${v.nodes[0]?.target.join(" ")} :: ${v.help}`),
    ).toEqual([]);
    expect(csp, "CSP blocked something").toEqual([]);
  });
}

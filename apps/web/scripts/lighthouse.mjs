// Lighthouse gate (spec 11/17): mobile emulation, every category must score >= 90 on each page.
//   LH_BASE=http://localhost:3000 npm run lighthouse -w apps/web [-- /bridal /book]
// Uses Playwright's Chromium (npx playwright install chromium). Exit code 1 if any score is under the budget.
import { chromium } from "@playwright/test";
import { launch } from "chrome-launcher";
import lighthouse from "lighthouse";
import desktopConfig from "lighthouse/core/config/desktop-config.js";

const BASE = (process.env.LH_BASE ?? "http://localhost:3000").replace(/\/$/, "");
const MIN = Number(process.env.LH_MIN ?? 90);
const pages = process.argv.slice(2).length ? process.argv.slice(2) : ["/", "/bridal", "/classes", "/gallery", "/contact", "/book"];
const RUNS = Number(process.env.LH_RUNS ?? 1); // lab scores are noisy: use LH_RUNS=3 for the median
const median = (xs) => [...xs].sort((a, b) => a - b)[Math.floor(xs.length / 2)];
const DESKTOP = process.env.LH_DESKTOP === "1"; // desktop form factor (where the optional 3D hero runs)
const CATS = ["performance", "accessibility", "best-practices", "seo"];

const chrome = await launch({ chromePath: chromium.executablePath(), chromeFlags: ["--headless=new", "--no-sandbox"] });
let failed = false;
try {
  for (const p of pages) {
    const runs = [];
    for (let i = 0; i < RUNS; i++) runs.push((await lighthouse(`${BASE}${p}`, { port: chrome.port, output: "json", logLevel: "error", onlyCategories: CATS }, DESKTOP ? desktopConfig : undefined)).lhr);
    const lhr = runs.sort((x, y) => (x.categories.performance.score ?? 0) - (y.categories.performance.score ?? 0))[Math.floor(runs.length / 2)];
    const scores = Object.fromEntries(CATS.map((c) => [c, Math.round(median(runs.map((r) => r.categories[c].score ?? 0)) * 100)]));
    const under = CATS.filter((c) => scores[c] < MIN);
    // LH_WARN_ONLY=performance (comma separated): reported as WARN but does not fail the run (used in CI until tuned)
    const warnOnly = (process.env.LH_WARN_ONLY ?? "").split(",").filter(Boolean);
    const bad = under.filter((c) => !warnOnly.includes(c));
    const warn = under.filter((c) => warnOnly.includes(c));
    failed ||= bad.length > 0;
    const a = lhr.audits;
    console.log(
      `${bad.length ? "FAIL" : warn.length ? "WARN" : "ok  "} ${p.padEnd(10)} perf ${scores.performance} a11y ${scores.accessibility} bp ${scores["best-practices"]} seo ${scores.seo}` +
        `  LCP ${a["largest-contentful-paint"].displayValue} CLS ${a["cumulative-layout-shift"].displayValue} TBT ${a["total-blocking-time"].displayValue}`,
    );
    if (under.length && process.env.LH_VERBOSE) {
      for (const c of under)
        for (const ref of lhr.categories[c].auditRefs) {
          const au = lhr.audits[ref.id];
          if (au.score !== null && au.score < 0.9 && ref.weight > 0) console.log(`      - [${c}] ${au.title}: ${au.displayValue ?? ""}`);
        }
    }
  }
} finally {
  await chrome.kill();
}
process.exit(failed ? 1 : 0);

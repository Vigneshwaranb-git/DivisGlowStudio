// Broken-link check (spec 13/17): crawls every URL in sitemap.xml, then checks each internal link found on them.
//   LINK_BASE=https://example.com npm run check:links -w apps/web          (add LINK_EXTERNAL=1 to HEAD-check external links)
const BASE = (process.env.LINK_BASE ?? "http://localhost:3000").replace(/\/$/, "");
const EXTERNAL = process.env.LINK_EXTERNAL === "1";

const get = async (url, init) => {
  try {
    return await fetch(url, { redirect: "follow", ...init });
  } catch (e) {
    return { ok: false, status: 0, text: async () => "", error: String(e) };
  }
};

const sm = await get(`${BASE}/sitemap.xml`);
if (!sm.ok) {
  console.error(`Cannot read ${BASE}/sitemap.xml (status ${sm.status})`);
  process.exit(1);
}
const pages = [...new Set([...(await sm.text()).matchAll(/<loc>([^<]+)<\/loc>/g)].map((m) => new URL(m[1]).pathname))];
const found = new Map(); // url -> first page that links to it
for (const path of pages) {
  const res = await get(`${BASE}${path}`);
  if (!res.ok) {
    found.set(`${BASE}${path}`, "sitemap");
    continue;
  }
  for (const m of (await res.text()).matchAll(/<a\s[^>]*href="([^"#]+)[^"]*"/g)) {
    const href = m[1].replace(/&amp;/g, "&");
    if (/^(mailto:|tel:|javascript:)/i.test(href)) continue;
    const url = new URL(href, `${BASE}${path}`);
    if (url.origin === BASE) found.set(url.origin + url.pathname + url.search, path);
    else if (EXTERNAL) found.set(url.href, path);
  }
}
const broken = [];
for (const [url, from] of found) {
  const res = await get(url, { method: url.startsWith(BASE) ? "GET" : "HEAD" });
  if (!res.ok && res.status !== 405 && res.status !== 403 && res.status !== 999) broken.push(`${res.status || "ERR"} ${url}  (linked from ${from})`);
}
console.log(`Checked ${found.size} links on ${pages.length} pages.`);
if (broken.length) {
  console.error(`Broken links:\n  ${broken.join("\n  ")}`);
  process.exit(1);
}
console.log("No broken links.");

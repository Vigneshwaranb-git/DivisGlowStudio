// Starts `next start`, then warms the cache: marketing pages were prerendered at image build time without the
// API, so once the API answers we revalidate every tag and request the pages once.
import { spawn } from "node:child_process";

const PORT = process.env.PORT ?? "3000";
const base = `http://127.0.0.1:${PORT}`;
const api = (process.env.API_INTERNAL_URL || process.env.NEXT_PUBLIC_API_URL || "").replace(/\/$/, "");
const TAGS = ["services", "classes", "gallery", "testimonials", "faqs", "settings", "instagram"];
const PAGES = ["/", "/bridal", "/services", "/classes", "/gallery", "/reviews", "/faq", "/about", "/contact", "/book"];

const server = spawn("npx", ["next", "start", "-p", PORT, "-H", "0.0.0.0"], { stdio: "inherit" });
server.on("exit", (code) => process.exit(code ?? 0));
for (const sig of ["SIGTERM", "SIGINT"]) process.on(sig, () => server.kill(sig));

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function ok(url, init) {
  try {
    return (await fetch(url, init)).ok;
  } catch {
    return false;
  }
}

async function warm() {
  for (let i = 0; i < 90 && !(await ok(`${base}/`)); i++) await sleep(1000); // web up
  for (let i = 0; i < 90 && api && !(await ok(`${api}/settings/public`)); i++) await sleep(2000); // API up
  const secret = process.env.REVALIDATE_SECRET;
  if (secret) {
    await ok(`${base}/api/revalidate`, {
      method: "POST",
      headers: { "content-type": "application/json", "x-revalidate-secret": secret },
      body: JSON.stringify({ tags: TAGS }),
    });
  }
  for (let pass = 0; pass < 2; pass++) for (const p of PAGES) await ok(`${base}${p}`); // stale first, fresh second
  console.log("[warm] pages refreshed from the API");
}
warm().catch((e) => console.error("[warm] failed:", e));

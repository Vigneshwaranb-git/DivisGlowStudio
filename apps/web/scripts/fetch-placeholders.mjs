#!/usr/bin/env node
/**
 * Fetch sample (stock) photos/video for the placeholder slots, using the OFFICIAL Pexels / Unsplash
 * APIs (free keys). Records photographer, source URL and licence in public/placeholders/placeholders.json.
 *
 *   node scripts/fetch-placeholders.mjs search   # candidates + contact sheets -> scripts/.placeholder-candidates/
 *   node scripts/fetch-placeholders.mjs fetch    # download the picks in scripts/placeholder-picks.json
 *
 * Keys come from the environment or the repo-root .env (never committed):
 *   PEXELS_API_KEY=...   UNSPLASH_ACCESS_KEY=...   (Pexels is required for the hero video)
 *
 * picks file: { "bridal-1": { "provider": "pexels", "id": 123456 }, "hero-video": { "provider": "pexels", "id": 789 } }
 */
import { execFile } from "node:child_process";
import { mkdir, readFile, writeFile, stat, rm } from "node:fs/promises";
import { existsSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { promisify } from "node:util";
import sharp from "sharp";

const run = promisify(execFile);
const here = path.dirname(fileURLToPath(import.meta.url));
const webRoot = path.resolve(here, "..");
const outDir = path.join(webRoot, "public", "placeholders");
const candDir = path.join(here, ".placeholder-candidates");
const manifestPath = path.join(outDir, "placeholders.json");
const picksPath = path.join(here, "placeholder-picks.json");
const slots = JSON.parse(await readFile(path.join(here, "placeholder-slots.json"), "utf8"));

const LICENCES = {
  pexels: { licence: "Pexels License", licenceUrl: "https://www.pexels.com/license/" },
  unsplash: { licence: "Unsplash License", licenceUrl: "https://unsplash.com/license" },
};
const ALLOWED_HOSTS = [".pexels.com", ".unsplash.com"];
const MAX_IMAGE_BYTES = 25 * 1024 * 1024;
const MAX_VIDEO_BYTES = 80 * 1024 * 1024;

// ---- env -------------------------------------------------------------------------------------------
async function loadEnv() {
  const file = path.resolve(webRoot, "..", "..", ".env");
  if (!existsSync(file)) return;
  for (const line of (await readFile(file, "utf8")).split(/\r?\n/)) {
    const m = line.match(/^\s*([A-Z0-9_]+)\s*=\s*(.*)\s*$/);
    if (m && !(m[1] in process.env)) process.env[m[1]] = m[2].replace(/^["']|["']$/g, "");
  }
}
await loadEnv();
const PEXELS = process.env.PEXELS_API_KEY;
const UNSPLASH = process.env.UNSPLASH_ACCESS_KEY;

// ---- http ------------------------------------------------------------------------------------------
async function getJson(url, headers) {
  const res = await fetch(url, { headers });
  if (res.status === 401 || res.status === 403) throw new Error(`${new URL(url).host}: API key rejected (${res.status})`);
  if (res.status === 429) throw new Error(`${new URL(url).host}: rate limited, try again later`);
  if (!res.ok) throw new Error(`${url} -> HTTP ${res.status}`);
  return res.json();
}

async function download(url, maxBytes) {
  const host = new URL(url).hostname;
  if (!ALLOWED_HOSTS.some((s) => host.endsWith(s))) throw new Error(`Refusing to download from ${host}`);
  const res = await fetch(url);
  if (!res.ok) throw new Error(`download ${url} -> HTTP ${res.status}`);
  const len = Number(res.headers.get("content-length") ?? 0);
  if (len > maxBytes) throw new Error(`file too large (${len} bytes)`);
  const buf = Buffer.from(await res.arrayBuffer());
  if (buf.length > maxBytes) throw new Error("file too large");
  return buf;
}

const pexelsHeaders = () => ({ Authorization: PEXELS });
const unsplashHeaders = () => ({ Authorization: `Client-ID ${UNSPLASH}`, "Accept-Version": "v1" });

// ---- search ----------------------------------------------------------------------------------------
async function searchSlot(slot) {
  const out = [];
  if (slot.kind === "video") {
    if (!PEXELS) return out;
    const j = await getJson(
      `https://api.pexels.com/videos/search?query=${encodeURIComponent(slot.query)}&orientation=${slot.orientation}&size=medium&per_page=10`,
      pexelsHeaders(),
    );
    for (const v of j.videos ?? []) {
      out.push({ provider: "pexels", id: v.id, url: v.url, photographer: v.user?.name, thumb: v.image, duration: v.duration, w: v.width, h: v.height });
    }
    return out;
  }
  if (PEXELS) {
    const j = await getJson(
      `https://api.pexels.com/v1/search?query=${encodeURIComponent(slot.query)}&orientation=${slot.orientation}&per_page=8`,
      pexelsHeaders(),
    );
    for (const p of j.photos ?? []) {
      out.push({ provider: "pexels", id: p.id, url: p.url, photographer: p.photographer, alt: p.alt, thumb: p.src.medium, w: p.width, h: p.height });
    }
  }
  if (UNSPLASH) {
    const j = await getJson(
      `https://api.unsplash.com/search/photos?query=${encodeURIComponent(slot.query)}&orientation=${slot.orientation}&per_page=6`,
      unsplashHeaders(),
    );
    for (const p of j.results ?? []) {
      out.push({ provider: "unsplash", id: p.id, url: p.links.html, photographer: p.user.name, alt: p.alt_description, thumb: p.urls.small, w: p.width, h: p.height });
    }
  }
  return out;
}

async function contactSheet(slotId, cands) {
  const cell = 280;
  const tiles = [];
  for (const [i, c] of cands.entries()) {
    try {
      const buf = await download(c.thumb, MAX_IMAGE_BYTES);
      const img = await sharp(buf).resize(cell, cell, { fit: "cover" }).toBuffer();
      const label = `${c.provider}:${c.id}${c.duration ? ` ${c.duration}s` : ""}`;
      const svg = Buffer.from(
        `<svg width="${cell}" height="26"><rect width="100%" height="100%" fill="#000" opacity=".7"/><text x="6" y="18" font-size="14" fill="#fff" font-family="sans-serif">${label}</text></svg>`,
      );
      tiles.push({ input: await sharp(img).composite([{ input: svg, gravity: "south" }]).toBuffer(), left: (i % 4) * cell, top: Math.floor(i / 4) * cell });
    } catch (e) {
      console.warn(`  thumb skipped for ${c.provider}:${c.id}: ${e.message}`);
    }
  }
  if (!tiles.length) return;
  const rows = Math.ceil(cands.length / 4);
  await sharp({ create: { width: cell * 4, height: cell * rows, channels: 3, background: "#fff" } })
    .composite(tiles)
    .jpeg({ quality: 70 })
    .toFile(path.join(candDir, `${slotId}.jpg`));
}

async function search() {
  if (!PEXELS && !UNSPLASH) throw new Error("Set PEXELS_API_KEY (and optionally UNSPLASH_ACCESS_KEY) in .env");
  await rm(candDir, { recursive: true, force: true });
  await mkdir(candDir, { recursive: true });
  const all = {};
  for (const slot of slots) {
    process.stdout.write(`searching ${slot.id} ... `);
    const cands = await searchSlot(slot);
    all[slot.id] = cands.map((c) => Object.fromEntries(Object.entries(c).filter(([k]) => k !== "thumb")));
    await contactSheet(slot.id, cands);
    console.log(`${cands.length} candidates`);
  }
  await writeFile(path.join(candDir, "candidates.json"), JSON.stringify(all, null, 2));
  console.log(`\nContact sheets in ${path.relative(process.cwd(), candDir)}. Write scripts/placeholder-picks.json then run: fetch`);
}

// ---- fetch -----------------------------------------------------------------------------------------
async function blurDataURL(buf) {
  const tiny = await sharp(buf).resize(10, 10, { fit: "inside" }).webp({ quality: 40 }).toBuffer();
  return `data:image/webp;base64,${tiny.toString("base64")}`;
}

async function fetchPexelsPhoto(id) {
  const p = await getJson(`https://api.pexels.com/v1/photos/${id}`, pexelsHeaders());
  return { source: "pexels", sourceUrl: p.url, photographer: p.photographer, photographerUrl: p.photographer_url, alt: p.alt, downloadUrl: p.src.large2x };
}

async function fetchUnsplashPhoto(id) {
  const p = await getJson(`https://api.unsplash.com/photos/${id}`, unsplashHeaders());
  // Unsplash API guideline: report the download.
  await fetch(p.links.download_location, { headers: unsplashHeaders() }).catch(() => {});
  return {
    source: "unsplash",
    sourceUrl: p.links.html,
    photographer: p.user.name,
    photographerUrl: p.user.links.html,
    alt: p.alt_description ?? p.description,
    downloadUrl: `${p.urls.raw}&w=1600&q=82&fm=jpg`,
  };
}

async function saveImage(slot, meta) {
  const raw = await download(meta.downloadUrl, MAX_IMAGE_BYTES);
  const img = sharp(raw).rotate().resize({ width: 1600, height: 1600, fit: "inside", withoutEnlargement: true });
  const buf = await img.jpeg({ quality: 80, mozjpeg: true }).toBuffer(); // strips metadata
  const info = await sharp(buf).metadata();
  const file = `${slot.id}.jpg`;
  await writeFile(path.join(outDir, file), buf);
  return { file, width: info.width, height: info.height, blurDataURL: await blurDataURL(buf) };
}

async function ffmpegAvailable() {
  try {
    await run("ffmpeg", ["-version"]);
    return true;
  } catch {
    return false;
  }
}

async function saveVideo(slot, id) {
  const v = await getJson(`https://api.pexels.com/videos/videos/${id}`, pexelsHeaders());
  const files = (v.video_files ?? []).filter((f) => f.file_type === "video/mp4" && f.height > f.width);
  if (!files.length) throw new Error(`video ${id} has no portrait mp4`);
  // smallest file that is still at least 540 wide
  files.sort((a, b) => a.width - b.width);
  const pick = files.find((f) => f.width >= 540) ?? files[files.length - 1];
  const raw = await download(pick.link, MAX_VIDEO_BYTES);
  const tmp = path.join(outDir, `.tmp-${slot.id}.mp4`);
  const finalPath = path.join(outDir, `${slot.id}.mp4`);
  await writeFile(tmp, raw);
  if (await ffmpegAvailable()) {
    // Spec 11: hero video <= 2-3 MB, H.264 mp4, no audio, fast start. Trim to 12s, max 720x1280.
    await run("ffmpeg", ["-y", "-i", tmp, "-t", "12", "-an", "-vf", "scale='min(720,iw)':-2", "-c:v", "libx264", "-crf", "30", "-preset", "slow", "-movflags", "+faststart", "-pix_fmt", "yuv420p", finalPath]);
    await rm(tmp);
  } else {
    console.warn("  ffmpeg not found: using the downloaded file as-is (may exceed the 3 MB budget)");
    await writeFile(finalPath, raw);
    await rm(tmp);
  }
  const posterFile = `${slot.id}-poster.jpg`;
  const posterPath = path.join(outDir, posterFile);
  let poster = null;
  if (await ffmpegAvailable()) {
    await run("ffmpeg", ["-y", "-ss", "1", "-i", finalPath, "-frames:v", "1", "-q:v", "3", posterPath]);
    const buf = await readFile(posterPath);
    const info = await sharp(buf).metadata();
    poster = { file: posterFile, width: info.width, height: info.height, blurDataURL: await blurDataURL(buf) };
  }
  const size = (await stat(finalPath)).size;
  console.log(`  video ${(size / 1048576).toFixed(2)} MB${size > 3 * 1048576 ? "  (over the 3 MB budget!)" : ""}`);
  return { file: `${slot.id}.mp4`, poster, meta: { source: "pexels", sourceUrl: v.url, photographer: v.user?.name, photographerUrl: v.user?.url } };
}

async function fetchPicks() {
  if (!existsSync(picksPath)) throw new Error("scripts/placeholder-picks.json not found");
  const picks = JSON.parse(await readFile(picksPath, "utf8"));
  await mkdir(outDir, { recursive: true });
  const manifest = [];
  for (const slot of slots) {
    const pick = picks[slot.id];
    if (!pick) {
      console.warn(`no pick for ${slot.id}, skipping`);
      continue;
    }
    process.stdout.write(`fetching ${slot.id} (${pick.provider}:${pick.id}) ... `);
    const base = { source: pick.provider, ...LICENCES[pick.provider], usedIn: slot.usedIn };
    if (slot.kind === "video") {
      const { file, poster, meta } = await saveVideo(slot, pick.id);
      if (poster) {
        manifest.push({ id: `${slot.id}-poster`, kind: "image", file: poster.file, ...base, ...meta, alt: "Sample bridal video poster", width: poster.width, height: poster.height, blurDataURL: poster.blurDataURL, usedIn: slot.usedIn });
      }
      manifest.push({ id: slot.id, kind: "video", file, ...base, ...meta, poster: poster ? `${slot.id}-poster` : undefined });
    } else {
      const meta = pick.provider === "unsplash" ? await fetchUnsplashPhoto(pick.id) : await fetchPexelsPhoto(pick.id);
      const saved = await saveImage(slot, meta);
      const rest = Object.fromEntries(Object.entries(meta).filter(([k]) => k !== "downloadUrl"));
      manifest.push({ id: slot.id, kind: "image", ...base, ...rest, alt: slot.altOverride ?? `Sample image: ${meta.alt || slot.query}`, gallery: slot.gallery, ...saved });
    }
    console.log("ok");
  }
  await writeFile(manifestPath, JSON.stringify(manifest, null, 2) + "\n");
  const bytes = (await Promise.all(manifest.map((m) => stat(path.join(outDir, m.file)).then((s) => s.size)))).reduce((a, b) => a + b, 0);
  console.log(`\nWrote ${manifest.length} entries to public/placeholders/placeholders.json (${(bytes / 1048576).toFixed(1)} MB total)`);
}

const cmd = process.argv[2];
try {
  if (cmd === "search") await search();
  else if (cmd === "fetch") await fetchPicks();
  else console.log("usage: fetch-placeholders.mjs <search|fetch>");
} catch (e) {
  console.error(`\nERROR: ${e.message}`);
  process.exit(1);
}

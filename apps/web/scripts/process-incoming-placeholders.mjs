#!/usr/bin/env node
/**
 * Process manually downloaded Pexels media in public/placeholders/incoming/ into optimised
 * placeholder assets and public/placeholders/placeholders.json. (Replaces the API search step.)
 *
 *   node scripts/process-incoming-placeholders.mjs
 *
 * - Photos: auto-rotate, max 1800px on the long side, mozjpeg q78, metadata stripped, 10px blur preview.
 * - Hero video: trimmed, 720p portrait, 24 fps, no audio, H.264, faststart, encoded to stay under 3 MB.
 * - Credits: photographer names are derived from the Pexels filenames (pexels-<name>-<id>.jpg), so they are
 *   marked credit_verified:false. Pexels video filenames carry no photographer: fill those in by hand.
 *
 * incoming/ is git-ignored (originals are large). The processed outputs are committed.
 */
import { execFileSync } from "node:child_process";
import { mkdir, readFile, readdir, stat, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import sharp from "sharp";

const here = path.dirname(fileURLToPath(import.meta.url));
const outDir = path.resolve(here, "..", "public", "placeholders");
const inDir = path.join(outDir, "incoming");

const LICENCE = { licence: "Pexels licence", licenceUrl: "https://www.pexels.com/license/" };
const HERO_MAX_BYTES = 3_000_000;
const HERO = { source: "15980561_2160_3840_25fps.mp4", start: 3, seconds: 14, id: "hero-video" };

/** file -> slot. Slot ids are referenced only from lib/slots.ts. */
const PHOTOS = {
  "pexels-abhishek-kumar-100706288-9419212.jpg": { id: "saree-draping-1", gallery: "saree-draping", usedIn: ["Home saree card", "Services", "Gallery"], alt: "Sample image: woman in an orange and red silk saree with gold jewellery, studio portrait" },
  "pexels-abhishek-kumar-100706288-9419215.jpg": { id: "makeup-application-1", gallery: "bridal", usedIn: ["Home features (makeup)", "Gallery"], alt: "Sample image: close-up of bridal makeup with eyes closed and a gold maang tikka" },
  "pexels-deepak-ramesha-294760-7868746.jpg": { id: "party-1", gallery: "party", usedIn: ["Home party card", "Services", "Gallery"], alt: "Sample image: smiling woman in a pink blouse and green silk saree, seen from above" },
  "pexels-dream_-makkerzz-1603229-28428036.jpg": { id: "bridal-hair-1", gallery: "bridal", usedIn: ["Home features (hair)", "Gallery"], alt: "Sample image: woman with jasmine flowers in her hair and a white saree holding a peacock feather" },
  "pexels-krishna-19757468.jpg": { id: "saree-draping-2", gallery: "saree-draping", usedIn: ["Gallery"], alt: "Sample image: woman in a green and pink silk saree with a long gold necklace and jasmine flowers" },
  "pexels-krishna-19891850.jpg": { id: "bridal-1", gallery: "bridal", usedIn: ["Home bridal card", "Bridal packages (cover)", "Gallery"], alt: "Sample image: woman in a red silk saree with jasmine in her hair touching a gold earring" },
  "pexels-madhu-ramanan-3032667-6986012.jpg": { id: "after-1", gallery: "bridal", usedIn: ["Home before/after slider (AFTER)", "Gallery"], alt: "Sample image: close-up of bold bridal eye makeup with a gold maang tikka and nose ring" },
  "pexels-satyampixels-39280284.jpg": { id: "before-1", gallery: "bridal", usedIn: ["Home before/after slider (BEFORE)", "Gallery"], alt: "Sample image: woman with red flowers in her hair and a white saree, side profile in daylight" },
  "pexels-satyampixels-39280296.jpg": { id: "reception-1", gallery: "reception", usedIn: ["Gallery"], alt: "Sample image: close-up side profile with gold temple jewellery and a white saree" },
  "pexels-shootsaga-37597722.jpg": { id: "saree-pleats-1", gallery: "saree-draping", usedIn: ["Classes (card + detail)", "Gallery"], alt: "Sample image: woman in a red silk saree with a gold waist belt and necklace in a garden" },
  "pexels-shootsaga-37597727.jpg": { id: "bridal-2", gallery: "reception", usedIn: ["Gallery"], alt: "Sample image: woman in a red silk saree with a long gold necklace, three-quarter view" },
  "pexels-shootsaga-37597730.jpg": { id: "bridal-3", gallery: "bridal", usedIn: ["Gallery"], alt: "Sample image: woman in a red silk saree with gold jewellery looking down" },
  "pexels-skgphotography-29370687.jpg": { id: "makeup-studio-1", gallery: "bridal", usedIn: ["About page", "Gallery"], alt: "Sample image: bride in a maroon lehenga with dupatta, red chura bangles and gold jewellery" },
};

const titleCase = (s) => s.split(/[-_]+/).filter(Boolean).map((w) => w[0].toUpperCase() + w.slice(1)).join(" ");

/** pexels-<name parts>-<userId?>-<photoId>.jpg  ->  photographer + ids (derived, unverified) */
function parseFilename(file) {
  const base = file.replace(/\.jpg$/i, "").replace(/^pexels-/, "");
  const parts = base.split("-");
  const photoId = parts.pop();
  let userId = null;
  if (parts.length > 1 && /^\d{4,}$/.test(parts[parts.length - 1])) userId = parts.pop();
  const slug = parts.join("-");
  return {
    photoId,
    photographer: titleCase(slug),
    photographerUrl: userId ? `https://www.pexels.com/@${slug}-${userId}/` : null,
    sourceUrl: `https://www.pexels.com/photo/${photoId}/`,
  };
}

async function blurDataURL(buf) {
  const tiny = await sharp(buf).resize(10, 10, { fit: "inside" }).webp({ quality: 40 }).toBuffer();
  return `data:image/webp;base64,${tiny.toString("base64")}`;
}

const ffmpeg = (...args) => execFileSync("ffmpeg", ["-hide_banner", "-loglevel", "error", "-y", ...args], { stdio: "inherit" });

async function processPhoto(file, slot) {
  const buf = await sharp(path.join(inDir, file))
    .rotate()
    .resize({ width: 1800, height: 1800, fit: "inside", withoutEnlargement: true })
    .jpeg({ quality: 78, mozjpeg: true })
    .toBuffer();
  const meta = await sharp(buf).metadata();
  const name = `${slot.id}.jpg`;
  await writeFile(path.join(outDir, name), buf);
  const c = parseFilename(file);
  return {
    id: slot.id,
    kind: "image",
    file: name,
    isPlaceholder: true,
    source: "pexels",
    sourceUrl: c.sourceUrl,
    photographer: c.photographer,
    photographerUrl: c.photographerUrl,
    credit_verified: false,
    ...LICENCE,
    alt: slot.alt,
    width: meta.width,
    height: meta.height,
    bytes: buf.length,
    blurDataURL: await blurDataURL(buf),
    gallery: slot.gallery,
    usedIn: slot.usedIn,
    originalFile: file,
  };
}

async function processHero() {
  const src = path.join(inDir, HERO.source);
  const out = path.join(outDir, `${HERO.id}.mp4`);
  // Bitrate-targeted encode; step the bitrate down until the file fits the budget.
  let kbps = 1500;
  for (;;) {
    ffmpeg("-ss", String(HERO.start), "-t", String(HERO.seconds), "-i", src, "-an",
      "-vf", "scale=720:1280:flags=lanczos,fps=24", "-c:v", "libx264", "-profile:v", "main", "-level", "3.1",
      "-preset", "slower", "-b:v", `${kbps}k`, "-maxrate", `${Math.round(kbps * 1.25)}k`, "-bufsize", `${kbps * 2}k`,
      "-pix_fmt", "yuv420p", "-movflags", "+faststart", out);
    const size = (await stat(out)).size;
    console.log(`  hero @ ${kbps} kbps -> ${(size / 1e6).toFixed(2)} MB`);
    if (size <= HERO_MAX_BYTES - 60_000 || kbps <= 600) break; // leave headroom under the 3 MB cap
    kbps = Math.round(kbps * 0.85);
  }
  const posterPath = path.join(outDir, `${HERO.id}-poster.jpg`);
  ffmpeg("-ss", "0.4", "-i", out, "-frames:v", "1", "-q:v", "3", posterPath);
  // Read into memory first: on Windows sharp would otherwise keep the file locked while we overwrite it.
  const poster = await sharp(await readFile(posterPath)).jpeg({ quality: 76, mozjpeg: true }).toBuffer();
  await writeFile(posterPath, poster);
  const pm = await sharp(poster).metadata();
  const info = JSON.parse(execFileSync("ffprobe", ["-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,duration", "-of", "json", out]).toString()).streams[0];
  const bytes = (await stat(out)).size;
  const vid = HERO.source.match(/^(\d+)_/)[1];
  const credit = {
    source: "pexels",
    sourceUrl: `https://www.pexels.com/video/${vid}/`,
    photographer: `Unknown (Pexels video ${vid})`,
    photographerUrl: null,
    credit_verified: false,
    note: "Pexels video filenames carry no photographer name. Fill photographer/photographerUrl from the Pexels page.",
    ...LICENCE,
  };
  return [
    { id: `${HERO.id}-poster`, kind: "image", file: `${HERO.id}-poster.jpg`, isPlaceholder: true, ...credit, alt: "Sample video poster: woman in a red silk saree and gold jewellery in a garden", width: pm.width, height: pm.height, bytes: poster.length, blurDataURL: await blurDataURL(poster), usedIn: ["Home hero poster (LCP)"] },
    { id: HERO.id, kind: "video", file: `${HERO.id}.mp4`, isPlaceholder: true, ...credit, poster: `${HERO.id}-poster`, width: info.width, height: info.height, durationSeconds: Number(Number(info.duration).toFixed(1)), bytes, usedIn: ["Home hero (portrait video)"], originalFile: HERO.source },
  ];
}

async function main() {
  await mkdir(outDir, { recursive: true });
  const present = new Set(await readdir(inDir));
  const entries = [];
  for (const [file, slot] of Object.entries(PHOTOS)) {
    if (!present.has(file)) {
      console.warn(`missing ${file}, skipped`);
      continue;
    }
    process.stdout.write(`photo ${slot.id} ... `);
    entries.push(await processPhoto(file, slot));
    console.log("ok");
  }
  console.log("hero video ...");
  entries.push(...(await processHero()));
  entries.sort((a, b) => a.id.localeCompare(b.id));
  await writeFile(path.join(outDir, "placeholders.json"), JSON.stringify(entries, null, 2) + "\n");
  const total = entries.reduce((n, e) => n + e.bytes, 0);
  console.log(`\n${entries.length} entries, ${(total / 1e6).toFixed(1)} MB total (excluding incoming/)`);
  const unused = [...present].filter((f) => !(f in PHOTOS) && f !== HERO.source);
  if (unused.length) console.log(`not used: ${unused.join(", ")}`);
}

await main();

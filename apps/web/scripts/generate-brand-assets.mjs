#!/usr/bin/env node
/**
 * Derive production brand assets from the originals in /brand-source (never modified):
 *   - public/brand/logo-header.png   plum + gold on transparent, trimmed (header, light sections)
 *   - public/brand/logo-light.png    ivory + gold on transparent, trimmed (footer, dark sections)
 *   - apps/api/app/assets/watermark.png   transparent, for photo watermarking
 *   - app/icon.png, app/apple-icon.png (180), app/favicon.ico, public/icon-192.png, public/icon-512.png
 *
 * The supplied logo/watermark PNGs are opaque squares, so the background is removed with the standard
 * "colour to alpha" technique (alpha from distance to the sampled background colour).
 *
 *   node scripts/generate-brand-assets.mjs
 */
import { mkdir, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import sharp from "sharp";

const here = path.dirname(fileURLToPath(import.meta.url));
const webRoot = path.resolve(here, "..");
const repoRoot = path.resolve(webRoot, "..", "..");
const src = (f) => path.join(repoRoot, "brand-source", f);
const IVORY = [251, 247, 242];
const GOLD = [201, 163, 91]; // brand Champagne Gold (#C9A35B)
// Colour-to-alpha over-saturates colours that were designed on a pink/grey ground, so warm gold is pinned.
const isGold = (r, g, b) => r - b > 110 && r > 150;

/** Median colour of the outer 2% frame: robust against vignettes and noise. */
function sampleBackground(data, w, h) {
  const m = Math.max(4, Math.round(Math.min(w, h) * 0.02));
  const ch = [[], [], []];
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      if (x >= m && x < w - m && y >= m && y < h - m) continue;
      const i = (y * w + x) * 4;
      for (let c = 0; c < 3; c++) ch[c].push(data[i + c]);
    }
  }
  return ch.map((a) => (a.sort((p, q) => p - q), a[a.length >> 1]));
}

/** Colour-to-alpha. `floor` drops faint background texture; `recolor(r,g,b)` may remap kept colours. */
async function keyOut(file, { floor = 0.16, ceil = 0.55, recolor, bg } = {}) {
  const { data, info } = await sharp(file).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  const { width: w, height: h } = info;
  const B = bg ?? sampleBackground(data, w, h);
  const out = Buffer.alloc(w * h * 4);
  const rows = new Uint32Array(h);
  const cols = new Uint32Array(w);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const i = (y * w + x) * 4;
      let a = 0;
      for (let c = 0; c < 3; c++) {
        const p = data[i + c];
        const d = p > B[c] ? (p - B[c]) / (255 - B[c] || 1) : (B[c] - p) / (B[c] || 1);
        if (d > a) a = d;
      }
      // Anti-aliased art never reaches distance 1 (gold on pink peaks ~0.6): ramp floor..ceil to 0..1.
      a = Math.min(1, Math.max(0, (a - floor) / (ceil - floor)));
      if (a <= 0) continue;
      let rgb = [0, 1, 2].map((c) => Math.min(255, Math.max(0, Math.round(B[c] + (data[i + c] - B[c]) / Math.max(a, 0.001)))));
      if (isGold(...rgb)) rgb = GOLD;
      else if (recolor) rgb = recolor(...rgb);
      out[i] = rgb[0]; out[i + 1] = rgb[1]; out[i + 2] = rgb[2]; out[i + 3] = Math.round(a * 255);
      if (a > 0.3) {
        rows[y]++;
        cols[x]++;
      }
    }
  }
  // Ignore isolated specks: an edge row/column only counts if several solid pixels sit on it.
  const MIN = 4;
  const first = (arr) => arr.findIndex((n) => n >= MIN);
  const last = (arr) => arr.length - 1 - [...arr].reverse().findIndex((n) => n >= MIN);
  const minX = first(cols), maxX = last(cols), minY = first(rows), maxY = last(rows);
  const pad = Math.round(Math.max(maxX - minX, maxY - minY) * 0.03);
  if (maxX <= minX || maxY <= minY) throw new Error(`no artwork found in ${file}`);
  const left = Math.max(0, minX - pad);
  const top = Math.max(0, minY - pad);
  const right = Math.min(w - 1, maxX + pad);
  const bottom = Math.min(h - 1, maxY + pad);
  const box = { left, top, width: right - left + 1, height: bottom - top + 1 };
  return sharp(out, { raw: { width: w, height: h, channels: 4 } }).extract(box);
}

const luminance = (r, g, b) => 0.2126 * r + 0.7152 * g + 0.0722 * b;
// plum strokes (dark) -> ivory; the gold "GLOW STUDIO" (bright, warm) is kept.
const plumToIvory = (r, g, b) => (luminance(r, g, b) < 120 ? IVORY : [r, g, b]);

async function main() {
  const pub = path.join(webRoot, "public");
  const brandOut = path.join(pub, "brand");
  const appDir = path.join(webRoot, "app");
  const assets = path.join(repoRoot, "apps", "api", "app", "assets");
  await Promise.all([mkdir(brandOut, { recursive: true }), mkdir(assets, { recursive: true })]);

  // Logos
  const logoWidth = 1000;
  await (await keyOut(src("logo-main.png"))).resize({ width: logoWidth }).png({ compressionLevel: 9 }).toFile(path.join(brandOut, "logo-header.png"));
  await (await keyOut(src("logo-main.png"), { recolor: plumToIvory })).resize({ width: logoWidth }).png({ compressionLevel: 9 }).toFile(path.join(brandOut, "logo-light.png"));

  // Watermark (backend)
  await (await keyOut(src("watermark.png"))).resize({ width: 900 }).png({ compressionLevel: 9 }).toFile(path.join(assets, "watermark.png"));

  // Icons from favicon-512.png
  const fav = src("favicon-512.png");
  await sharp(fav).resize(512, 512).png().toFile(path.join(appDir, "icon.png"));
  await sharp(fav).resize(180, 180).png().toFile(path.join(appDir, "apple-icon.png"));
  await sharp(fav).resize(192, 192).png().toFile(path.join(pub, "icon-192.png"));
  await sharp(fav).resize(512, 512).png().toFile(path.join(pub, "icon-512.png"));

  // favicon.ico: PNG-compressed entries at 16/32/48
  const sizes = [16, 32, 48];
  const pngs = await Promise.all(sizes.map((s) => sharp(fav).resize(s, s).png().toBuffer()));
  const header = Buffer.alloc(6);
  header.writeUInt16LE(0, 0); header.writeUInt16LE(1, 2); header.writeUInt16LE(sizes.length, 4);
  let offset = 6 + 16 * sizes.length;
  const entries = pngs.map((buf, i) => {
    const e = Buffer.alloc(16);
    e[0] = sizes[i]; e[1] = sizes[i]; e.writeUInt16LE(1, 4); e.writeUInt16LE(32, 6);
    e.writeUInt32LE(buf.length, 8); e.writeUInt32LE(offset, 12);
    offset += buf.length;
    return e;
  });
  await writeFile(path.join(appDir, "favicon.ico"), Buffer.concat([header, ...entries, ...pngs]));
  console.log("brand assets written");
}

await main();

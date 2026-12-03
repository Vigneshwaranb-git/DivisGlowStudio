#!/usr/bin/env node
/**
 * Launch check: fail PRODUCTION builds while any placeholder (sample) image/video is still referenced.
 *
 * What counts as a reference (outside lib/placeholders.ts, scripts/ and tests):
 *   - a placeholder("id") / placeholderVideo("id") / placeholdersInCategory("x") call
 *   - a literal "/placeholders/" path
 * All sanctioned references live in lib/slots.ts; delete the fallbacks there at launch.
 *
 * Enforced when APP_ENV, NEXT_PUBLIC_APP_ENV or VERCEL_ENV is "production" (or with --enforce).
 * Otherwise it prints the list as a warning and exits 0.
 *
 * Exports `findReferences` for tests.
 */
import { readdir, readFile } from "node:fs/promises";
import { existsSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const SCAN_DIRS = ["app", "components", "lib"];
const SKIP_FILES = new Set([path.join("lib", "placeholders.ts")]);
const CALL = /\b(placeholder|placeholderVideo|placeholdersInCategory)\(\s*(["'`])([^"'`]*)\2\s*\)/g;
const LITERAL = /["'`]\/placeholders\/[^"'`]*["'`]/g;

async function* walk(dir) {
  for (const entry of await readdir(dir, { withFileTypes: true })) {
    const p = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      if (entry.name === "node_modules" || entry.name === ".next") continue;
      yield* walk(p);
    } else if (/\.(tsx?|jsx?|mjs)$/.test(entry.name) && !/\.(test|spec)\./.test(entry.name)) {
      yield p;
    }
  }
}

export async function findReferences(root) {
  const refs = [];
  for (const d of SCAN_DIRS) {
    const dir = path.join(root, d);
    if (!existsSync(dir)) continue;
    for await (const file of walk(dir)) {
      const rel = path.relative(root, file);
      if (SKIP_FILES.has(rel)) continue;
      const lines = (await readFile(file, "utf8")).split(/\r?\n/);
      lines.forEach((line, i) => {
        if (/^\s*(\/\/|\*|\/\*)/.test(line)) return; // comments
        for (const m of line.matchAll(CALL)) refs.push({ file: rel.replaceAll("\\", "/"), line: i + 1, ref: `${m[1]}("${m[3]}")` });
        for (const m of line.matchAll(LITERAL)) refs.push({ file: rel.replaceAll("\\", "/"), line: i + 1, ref: m[0] });
      });
    }
  }
  return refs;
}

/** Policy text that still needs the owner's decision: lines in lib/policies.ts with a TBD marker. */
export async function findPolicyTbd(root) {
  const file = path.join(root, "lib", "policies.ts");
  if (!existsSync(file)) return [];
  const MARK = "[" + "TBD";
  const out = [];
  const lines = (await readFile(file, "utf8")).split("\n");
  lines.forEach((raw, i) => {
    const line = raw.replace("\r", "");
    const t = line.trim();
    if (t.startsWith("//") || t.startsWith("*") || t.startsWith("/*")) return; // comments
    let from = 0;
    for (;;) {
      const at = line.indexOf(MARK, from);
      if (at === -1) break;
      const end = line.indexOf("]", at);
      out.push({ file: "lib/policies.ts", line: i + 1, ref: line.slice(at, end === -1 ? at + 60 : end + 1).slice(0, 60) });
      from = end === -1 ? line.length : end + 1;
    }
  });
  return out;
}

export function shouldEnforce(env = process.env, argv = process.argv) {
  return argv.includes("--enforce") || [env.APP_ENV, env.NEXT_PUBLIC_APP_ENV, env.VERCEL_ENV].includes("production");
}

async function main() {
  const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
  const refs = [...(await findReferences(root)), ...(await findPolicyTbd(root))];
  const enforce = shouldEnforce();
  if (!refs.length) {
    console.log("placeholder check: OK, no placeholder media or unfinished policy text");
    return;
  }
  const list = refs.map((r) => `  ${r.file}:${r.line}  ${r.ref}`).join("\n");
  if (enforce) {
    console.error(`\nplaceholder check FAILED: ${refs.length} sample-media reference(s) must be replaced before a production build:\n${list}\n`);
    console.error("Upload the studio's real media in the admin, then remove these fallbacks (see docs/PROGRESS.md).");
    process.exit(1);
  }
  console.warn(`placeholder check: ${refs.length} sample-media reference(s) (OK outside production, will FAIL production builds):\n${list}`);
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) await main();

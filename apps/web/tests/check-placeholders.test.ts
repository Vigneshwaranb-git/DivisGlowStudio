import { mkdir, mkdtemp, rm, writeFile } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
// @ts-expect-error plain .mjs script, no types
import { findReferences, shouldEnforce } from "../scripts/check-placeholders.mjs";

const script = path.resolve(__dirname, "../scripts/check-placeholders.mjs");
let root: string;

async function write(rel: string, content: string) {
  const file = path.join(root, rel);
  await mkdir(path.dirname(file), { recursive: true });
  await writeFile(file, content);
}

beforeEach(async () => {
  root = await mkdtemp(path.join(os.tmpdir(), "ph-check-"));
});
afterEach(async () => {
  await rm(root, { recursive: true, force: true });
});

describe("findReferences", () => {
  it("finds placeholder calls and literal paths with file:line", async () => {
    await write("lib/slots.ts", `const a = 1;\nexport const x = placeholder("bridal-1");\nconst v = placeholderVideo('hero-video');\n`);
    await write("app/page.tsx", `<img src="/placeholders/a.jpg" />`);
    const refs = await findReferences(root);
    expect(refs.map((r: { file: string; line: number }) => `${r.file}:${r.line}`).sort()).toEqual([
      "app/page.tsx:1",
      "lib/slots.ts:2",
      "lib/slots.ts:3",
    ]);
  });

  it("ignores comments, tests, the registry itself and unrelated code", async () => {
    await write("lib/placeholders.ts", `export const p = placeholder("x"); const u = "/placeholders/x.jpg";`);
    await write("lib/slots.ts", `// placeholder("commented-out")\n/**\n * placeholder("docs")\n */\nconst ok = 1;\n`);
    await write("components/a.test.tsx", `placeholder("in-test")`);
    await write("components/b.tsx", `const placeholderText = "enter name"; input.placeholder = "Name";`);
    expect(await findReferences(root)).toEqual([]);
  });

  it("ignores node_modules and .next", async () => {
    await write("lib/node_modules/x/index.ts", `placeholder("a")`);
    await write("app/.next/x.ts", `placeholder("a")`);
    expect(await findReferences(root)).toEqual([]);
  });
});

describe("shouldEnforce", () => {
  it("enforces for production env flags or --enforce only", () => {
    expect(shouldEnforce({ APP_ENV: "production" }, [])).toBe(true);
    expect(shouldEnforce({ NEXT_PUBLIC_APP_ENV: "production" }, [])).toBe(true);
    expect(shouldEnforce({ VERCEL_ENV: "production" }, [])).toBe(true);
    expect(shouldEnforce({ VERCEL_ENV: "preview" }, [])).toBe(false);
    expect(shouldEnforce({}, ["node", "x", "--enforce"])).toBe(true);
    expect(shouldEnforce({}, [])).toBe(false);
  });
});

describe("the real project", () => {
  const run = (env: Record<string, string>) => {
    const r = spawnSync("node", [script], { env: { ...process.env, ...env }, encoding: "utf8" });
    return { code: r.status, out: `${r.stdout}${r.stderr}` };
  };

  it("warns but passes outside production while sample media is referenced", () => {
    const r = run({ APP_ENV: "development", NEXT_PUBLIC_APP_ENV: "development", VERCEL_ENV: "" });
    expect(r.code).toBe(0);
    expect(r.out).toMatch(/sample-media reference/);
  });

  it("FAILS a production build while sample media is referenced", () => {
    const r = run({ APP_ENV: "production" });
    expect(r.code).toBe(1);
    expect(r.out).toMatch(/placeholder check FAILED/);
    expect(r.out).toMatch(/lib\/slots\.ts:\d+/); // tells you exactly where to look
  });
});

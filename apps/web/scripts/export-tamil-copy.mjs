#!/usr/bin/env node
// Writes docs/TAMIL_COPY_REVIEW.md from lib/copy-ta.json: one table the Tamil reviewer can mark up.
// Edit the Tamil in lib/copy-ta.json (or send corrections), then run: npm run copy:export -w apps/web
import { readFileSync, writeFileSync } from "node:fs";

const copy = JSON.parse(readFileSync(new URL("../lib/copy-ta.json", import.meta.url), "utf8"));
const groups = new Map();
for (const [key, v] of Object.entries(copy)) {
  const g = key.split(".")[0];
  if (!groups.has(g)) groups.set(g, []);
  groups.get(g).push([key, v]);
}
const esc = (s) => s.replaceAll("|", "\|");
let md = `# Tamil copy for review

**Status: DRAFT.** Drafted by an AI assistant, not a native speaker. Please have a Tamil speaker (ideally someone who knows bridal/beauty wording) check every line for:
meaning, natural spoken style (not stiff or literal), spelling, and respectful tone. Mark changes in the "Corrected Tamil" column, or edit \`apps/web/lib/copy-ta.json\` directly.

When the review is done, set \`NEXT_PUBLIC_TAMIL_REVIEWED=true\` at build time. Until then the Tamil pages show a "draft" note, are kept out of search engines and are not in the sitemap.

Not covered by this file (the owner types these in **Admin > Tamil text**): service names/descriptions, class names/summaries, FAQ questions/answers. Also still English: booking steps, gallery, reviews, about, footer, legal pages.

Keys are listed for the developer; reviewers can ignore them.

`;
for (const [g, rows] of groups) {
  md += `## ${g}\n\n| Key | English | Draft Tamil | Corrected Tamil |\n|---|---|---|---|\n`;
  for (const [k, v] of rows) md += `| \`${k}\` | ${esc(v.en)} | ${esc(v.ta)} |  |\n`;
  md += "\n";
}
writeFileSync(new URL("../../../docs/TAMIL_COPY_REVIEW.md", import.meta.url), md);
console.log(`wrote docs/TAMIL_COPY_REVIEW.md (${Object.keys(copy).length} strings)`);

import type { ReactNode } from "react";

/**
 * Renders the owner's article text: paragraphs, "## " headings, "- " lists, **bold**, *italic* and [text](url) links.
 * It builds React elements (never HTML strings), and only http(s), mailto and tel links are made clickable.
 */
const SAFE_LINK = /^(https?:\/\/|mailto:|tel:|\/(?!\/))/i;
const INLINE = /(\*\*[^*]+\*\*|\*[^*]+\*|\[[^\]]+\]\([^)\s]+\))/g;

export function inline(text: string): ReactNode[] {
  return text.split(INLINE).map((part, i) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) return <strong key={i}>{part.slice(2, -2)}</strong>;
    if (part.startsWith("*") && part.endsWith("*") && part.length > 2 && !part.startsWith("**")) return <em key={i}>{part.slice(1, -1)}</em>;
    const m = /^\[([^\]]+)\]\(([^)\s]+)\)$/.exec(part);
    if (m) {
      return SAFE_LINK.test(m[2]) ? (
        <a key={i} href={m[2]} className="font-semibold text-heading underline" {...(m[2].startsWith("http") ? { rel: "noopener noreferrer" } : {})}>
          {m[1]}
        </a>
      ) : (
        m[1]
      );
    }
    return part;
  });
}

type Block = { kind: "h2" | "h3" | "p" | "ul"; lines: string[] };

export function parseBlocks(body: string): Block[] {
  const blocks: Block[] = [];
  for (const chunk of body.split(/\n\s*\n/)) {
    const lines = chunk.split("\n").map((l) => l.trim()).filter(Boolean);
    if (!lines.length) continue;
    if (lines[0].startsWith("### ")) blocks.push({ kind: "h3", lines: [lines[0].slice(4)] });
    else if (lines[0].startsWith("## ")) blocks.push({ kind: "h2", lines: [lines[0].slice(3)] });
    else if (lines.every((l) => /^[-*] /.test(l))) blocks.push({ kind: "ul", lines: lines.map((l) => l.slice(2)) });
    else blocks.push({ kind: "p", lines: [lines.join(" ")] });
    if ((lines[0].startsWith("## ") || lines[0].startsWith("### ")) && lines.length > 1) blocks.push({ kind: "p", lines: [lines.slice(1).join(" ")] });
  }
  return blocks;
}

export function BlogBody({ body }: { body: string }) {
  return (
    <div className="space-y-5 text-lg leading-relaxed text-body">
      {parseBlocks(body).map((b, i) =>
        b.kind === "h2" ? (
          <h2 key={i} className="pt-4 text-3xl text-heading">{inline(b.lines[0])}</h2>
        ) : b.kind === "h3" ? (
          <h3 key={i} className="pt-2 text-2xl text-heading">{inline(b.lines[0])}</h3>
        ) : b.kind === "ul" ? (
          <ul key={i} className="list-disc space-y-2 pl-6">
            {b.lines.map((l, j) => <li key={j}>{inline(l)}</li>)}
          </ul>
        ) : (
          <p key={i}>{inline(b.lines[0])}</p>
        ),
      )}
    </div>
  );
}

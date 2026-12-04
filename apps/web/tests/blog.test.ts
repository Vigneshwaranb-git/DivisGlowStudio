import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { BlogBody, parseBlocks } from "@/components/blog-body";
import { blogPostingLd, postDescription } from "@/lib/blog";
import type { PostPage } from "@/lib/types";

const html = (body: string) => renderToStaticMarkup(createElement(BlogBody, { body }));

describe("blog body", () => {
  it("parses headings, lists and paragraphs", () => {
    const blocks = parseBlocks("## Heading\nfirst line\n\n- a\n- b\n\nplain\ntext");
    expect(blocks.map((b) => b.kind)).toEqual(["h2", "p", "ul", "p"]);
    expect(blocks[2].lines).toEqual(["a", "b"]);
    expect(blocks[3].lines).toEqual(["plain text"]);
  });

  it("renders bold, italic and safe links", () => {
    const out = html("A **bold** and *soft* word, see [our trial](https://example.com/x) or [book](/book).");
    expect(out).toContain("<strong>bold</strong>");
    expect(out).toContain("<em>soft</em>");
    expect(out).toContain('href="https://example.com/x"');
    expect(out).toContain('rel="noopener noreferrer"');
    expect(out).toContain('href="/book"');
  });

  it("never makes a javascript: or protocol-relative link, and never emits raw HTML", () => {
    const out = html("[x](javascript:alert(1)) [y](//evil.test) <script>alert(1)</script> <b>hi</b>");
    expect(out).not.toContain("href=");
    expect(out).not.toContain("<script>");
    expect(out).toContain("&lt;script&gt;");
    expect(out).toContain("x");
  });

  it("renders Tamil text unchanged", () => {
    expect(html("திருமண ஒப்பனை **முக்கியம்**")).toContain("<strong>முக்கியம்</strong>");
  });
});

const post: PostPage = {
  slug: "bridal-trial-guide", lang: "en", title: "Trial guide", excerpt: "x".repeat(200), author: null, published_at: "2026-01-02T00:00:00Z",
  updated_at: null, reading_minutes: 2, cover: null, body: "b", seo_title: null, seo_description: null, translation: null,
};

describe("blog helpers", () => {
  it("shortens long summaries for search results and prefers the owner's description", () => {
    expect(postDescription(post).length).toBeLessThanOrEqual(155);
    expect(postDescription({ ...post, seo_description: "  Custom  " })).toBe("Custom");
  });

  it("builds BlogPosting data with the right language and falls back to the studio as author", () => {
    const ld = blogPostingLd({ ...post, lang: "ta" }, "https://x.test", "Studio");
    expect(ld["@type"]).toBe("BlogPosting");
    expect(ld.inLanguage).toBe("ta-IN");
    expect(ld.author.name).toBe("Studio");
    expect(ld.mainEntityOfPage).toBe("https://x.test/blog/bridal-trial-guide");
    expect("image" in ld).toBe(false);
  });
});

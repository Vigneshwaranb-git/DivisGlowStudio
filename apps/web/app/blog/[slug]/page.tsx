import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { BlogBody } from "@/components/blog-body";
import { JsonLd, breadcrumbLd } from "@/components/json-ld";
import { MediaImage } from "@/components/media-image";
import { Unavailable } from "@/components/unavailable";
import { Button, PageHero } from "@/components/ui";
import { getPost } from "@/lib/api";
import { blogIndexPath, blogPostingLd, blogText, postDescription, postPath } from "@/lib/blog";
import { fromApiMedia } from "@/lib/media";
import { site } from "@/lib/site";

export const revalidate = 300;
// Created on demand (a post published later must appear without a rebuild); see app/areas/[slug].

type Props = { params: Promise<{ slug: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params;
  const r = await getPost(slug);
  if (r.state !== "ok") return { robots: { index: false } };
  const p = r.data;
  const languages = p.translation ? { [p.lang === "ta" ? "ta-IN" : "en-IN"]: postPath(p.slug), [p.translation.lang === "ta" ? "ta-IN" : "en-IN"]: postPath(p.translation.slug) } : undefined;
  return {
    title: p.seo_title?.trim() || p.title,
    description: postDescription(p),
    alternates: { canonical: postPath(p.slug), ...(languages && { languages }) },
    openGraph: { type: "article", url: postPath(p.slug), publishedTime: p.published_at ?? undefined, locale: p.lang === "ta" ? "ta_IN" : "en_IN" },
  };
}

export default async function PostPage({ params }: Props) {
  const { slug } = await params;
  const r = await getPost(slug);
  if (r.state === "missing") notFound();
  if (r.state === "down") return <Unavailable what="this article" />;
  const p = r.data;
  const t = blogText[p.lang];
  const cover = p.cover ? fromApiMedia(p.cover, p.title) : null;
  const tamil = p.lang === "ta";

  return (
    <>
      <JsonLd data={blogPostingLd(p, site.url, site.name, p.cover && !p.cover.is_placeholder ? p.cover.url : undefined)} />
      <JsonLd data={breadcrumbLd([{ name: t.home, path: "/" }, { name: t.title, path: blogIndexPath(p.lang) }, { name: p.title, path: postPath(p.slug) }])} />
      <div lang={p.lang} className={tamil ? "font-[family-name:var(--font-tamil)]" : ""}>
        <PageHero eyebrow={t.title} title={p.title} intro={p.excerpt} />
        <article className="mx-auto max-w-3xl px-4 py-12">
          <p className="mb-6 text-sm text-body-muted">
            {p.author ? `${p.author} · ` : ""}
            {p.reading_minutes} {t.min}
          </p>
          {cover && <MediaImage media={cover} fill priority sizes="(min-width: 768px) 768px, 100vw" wrapperClassName="mb-8 aspect-[16/9] rounded-2xl" />}
          <BlogBody body={p.body} />
        </article>
      </div>
      <nav aria-label="Article links" className="mx-auto flex max-w-3xl flex-wrap items-center gap-4 px-4 pb-16">
        <Link href={blogIndexPath(p.lang)} className="inline-flex min-h-11 items-center font-semibold text-heading underline" lang={p.lang}>
          {t.title}
        </Link>
        {p.translation && (
          <Link href={postPath(p.translation.slug)} hrefLang={p.translation.lang} lang={p.translation.lang} className="inline-flex min-h-11 items-center font-semibold text-heading underline">
            {t.other}
          </Link>
        )}
        <span className="ml-auto">
          <Button href="/book" variant="gold">Book Now</Button>
        </span>
      </nav>
    </>
  );
}

import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { MediaImage } from "@/components/media-image";
import { Section } from "@/components/ui";
import { blogText, postPath } from "@/lib/blog";
import { fromApiMedia } from "@/lib/media";
import type { PostSummary } from "@/lib/types";

function when(iso: string | null, lang: "en" | "ta"): string {
  return iso ? new Date(iso).toLocaleDateString(lang === "ta" ? "ta-IN" : "en-IN", { day: "numeric", month: "short", year: "numeric", timeZone: "Asia/Kolkata" }) : "";
}

export function BlogList({ posts, lang }: { posts: PostSummary[]; lang: "en" | "ta" }) {
  const t = blogText[lang];
  return (
    <Section>
      <div lang={lang === "ta" ? "ta" : undefined} className={lang === "ta" ? "font-[family-name:var(--font-tamil)]" : ""}>
        {posts.length === 0 ? (
          <p className="text-center text-body-muted">{t.empty}</p>
        ) : (
          <ul className="mx-auto grid max-w-5xl gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {posts.map((p) => (
              <li key={p.slug}>
                <article className="group relative flex h-full flex-col overflow-hidden rounded-2xl border border-line bg-surface shadow-sm shadow-black/30 transition duration-300 hover:-translate-y-1.5 hover:border-gold/60 hover:shadow-[0_0_30px_color-mix(in_srgb,var(--color-gold)_25%,transparent)]">
                  {p.cover && <MediaImage media={fromApiMedia(p.cover, p.title)} fill sizes="(min-width: 1024px) 33vw, (min-width: 640px) 50vw, 100vw" wrapperClassName="aspect-[4/3]" />}
                  <div className="flex flex-1 flex-col p-6">
                    <p className="text-sm text-body-muted">
                      {when(p.published_at, lang)} · {p.reading_minutes} {t.min}
                    </p>
                    <h2 className="mt-2 text-2xl text-heading">{p.title}</h2>
                    <p className="mt-2 flex-1 text-body-muted">{p.excerpt}</p>
                    <Link href={postPath(p.slug)} className="mt-5 inline-flex min-h-11 items-center gap-2 text-sm font-semibold text-heading">
                      {t.read} <ArrowRight className="size-4 text-gold" aria-hidden />
                      <span className="absolute inset-0" aria-hidden />
                    </Link>
                  </div>
                </article>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Section>
  );
}

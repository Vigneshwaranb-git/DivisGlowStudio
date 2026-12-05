import type { Metadata } from "next";
import Link from "next/link";
import { BlogList } from "@/components/blog-list";
import { JsonLd, breadcrumbLd } from "@/components/json-ld";
import { PageHero } from "@/components/ui";
import { getPosts } from "@/lib/api";
import { blogText } from "@/lib/blog";

export const revalidate = 300;

export const metadata: Metadata = {
  title: blogText.ta.title,
  description: blogText.ta.intro,
  alternates: { canonical: "/ta/blog", languages: { "en-IN": "/blog", "ta-IN": "/ta/blog" } },
};

export default async function TamilBlogPage() {
  const posts = await getPosts("ta");
  return (
    <>
      <JsonLd data={breadcrumbLd([{ name: blogText.ta.home, path: "/" }, { name: blogText.ta.title, path: "/ta/blog" }])} />
      <div lang="ta" className="font-[family-name:var(--font-tamil)]">
        <PageHero title={blogText.ta.title} intro={blogText.ta.intro} />
      </div>
      <BlogList posts={posts} lang="ta" />
      <p className="pb-12 text-center">
        <Link href="/blog" hrefLang="en" className="font-semibold text-heading underline">
          {blogText.ta.other}
        </Link>
      </p>
    </>
  );
}

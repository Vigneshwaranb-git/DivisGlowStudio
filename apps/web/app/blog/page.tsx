import type { Metadata } from "next";
import Link from "next/link";
import { BlogList } from "@/components/blog-list";
import { JsonLd, breadcrumbLd } from "@/components/json-ld";
import { PageHero } from "@/components/ui";
import { getPosts } from "@/lib/api";
import { blogText } from "@/lib/blog";

export const revalidate = 300;

export const metadata: Metadata = {
  title: "Blog",
  description: blogText.en.intro,
  alternates: { canonical: "/blog", languages: { "en-IN": "/blog", "ta-IN": "/ta/blog" } },
};

export default async function BlogPage() {
  const posts = await getPosts("en");
  return (
    <>
      <JsonLd data={breadcrumbLd([{ name: "Home", path: "/" }, { name: "Blog", path: "/blog" }])} />
      <PageHero title={blogText.en.title} intro={blogText.en.intro} />
      <BlogList posts={posts} lang="en" />
      <p className="pb-12 text-center">
        <Link href="/ta/blog" lang="ta" hrefLang="ta" className="font-semibold text-heading underline">
          {blogText.en.other}
        </Link>
      </p>
    </>
  );
}

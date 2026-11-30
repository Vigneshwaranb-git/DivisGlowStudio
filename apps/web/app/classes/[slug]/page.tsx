import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Button, Card, PageHero, Section } from "@/components/ui";
import { JsonLd, breadcrumbLd } from "@/components/json-ld";
import { classes, formatPrice } from "@/lib/content";
import { site } from "@/lib/site";

type Props = { params: Promise<{ slug: string }> };

export function generateStaticParams() {
  return classes.map((c) => ({ slug: c.slug }));
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params;
  const c = classes.find((x) => x.slug === slug);
  if (!c) return {};
  return { title: c.name, description: c.summary, alternates: { canonical: `/classes/${c.slug}` } };
}

export default async function ClassPage({ params }: Props) {
  const { slug } = await params;
  const c = classes.find((x) => x.slug === slug);
  if (!c) notFound();

  const courseLd = {
    "@context": "https://schema.org",
    "@type": "Course",
    name: c.name,
    description: c.summary,
    provider: { "@type": "Organization", name: site.name, url: site.url },
    ...(c.batches.length && {
      hasCourseInstance: c.batches.map((b) => ({
        "@type": "CourseInstance",
        courseMode: "onsite",
        startDate: b.startsAt,
      })),
    }),
  };

  return (
    <>
      <JsonLd data={courseLd} />
      <JsonLd
        data={breadcrumbLd([
          { name: "Home", path: "/" },
          { name: "Classes", path: "/classes" },
          { name: c.name, path: `/classes/${c.slug}` },
        ])}
      />
      <PageHero eyebrow="Class" title={c.name} intro={c.summary} />
      <Section>
        <div className="mx-auto max-w-3xl space-y-8">
          <p className="text-lg">{c.description}</p>
          {c.syllabus.length > 0 && (
            <div>
              <h2 className="text-2xl text-plum">Syllabus</h2>
              <ol className="mt-3 list-decimal space-y-1 pl-6">{c.syllabus.map((s) => <li key={s}>{s}</li>)}</ol>
            </div>
          )}
          {formatPrice(c.feePaise, "Fee") && <p className="font-serif text-3xl text-plum">{formatPrice(c.feePaise, "Fee")}</p>}
          <div>
            <h2 className="text-2xl text-plum">Upcoming batches</h2>
            {c.batches.length === 0 ? (
              <p className="mt-2 text-ink-muted">New batch dates will be announced soon. Contact us to join the waitlist.</p>
            ) : (
              <div className="mt-3 grid gap-4 sm:grid-cols-2">
                {c.batches.map((b) => (
                  <Card key={b.startsAt}>
                    <p className="font-semibold">
                      {new Date(b.startsAt).toLocaleString("en-IN", { dateStyle: "long", timeStyle: "short", timeZone: "Asia/Kolkata" })}
                    </p>
                    <p className="text-sm text-success">{b.seatsLeft > 0 ? `${b.seatsLeft} seats left` : "Full: join waitlist"}</p>
                  </Card>
                ))}
              </div>
            )}
          </div>
          <Button href="/book">{c.batches.length ? "Enrol" : "Join waitlist"}</Button>
        </div>
      </Section>
    </>
  );
}

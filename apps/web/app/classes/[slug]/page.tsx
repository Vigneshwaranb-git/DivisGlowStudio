import { TrackView } from "@/components/track-view";
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Button, Card, PageHero, Section } from "@/components/ui";
import { JsonLd, breadcrumbLd } from "@/components/json-ld";
import { MediaImage } from "@/components/media-image";
import { getClass, getClasses } from "@/lib/api";
import { formatDateTime, paragraphs, priceFrom } from "@/lib/format";
import { Unavailable } from "@/components/unavailable";
import { site } from "@/lib/site";
import { classCover } from "@/lib/slots";

export const revalidate = 300;

type Props = { params: Promise<{ slug: string }> };

export async function generateStaticParams() {
  return (await getClasses()).map((c) => ({ slug: c.slug }));
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params;
  const r = await getClass(slug);
  if (r.state !== "ok") return {};
  const c = r.data;
  return {
    title: c.seo_title ?? c.name,
    description: c.seo_description ?? c.summary ?? undefined,
    alternates: { canonical: `/classes/${c.slug}` },
  };
}

export default async function ClassPage({ params }: Props) {
  const { slug } = await params;
  const r = await getClass(slug);
  if (r.state === "missing") notFound();
  if (r.state === "down") return <Unavailable what="this class" />;
  const c = r.data;

  const courseLd = {
    "@context": "https://schema.org",
    "@type": "Course",
    name: c.name,
    description: c.summary ?? undefined,
    provider: { "@type": "Organization", name: site.name, url: site.url },
    ...(c.batches.length && {
      hasCourseInstance: c.batches.map((b) => ({
        "@type": "CourseInstance",
        courseMode: "onsite",
        startDate: b.starts_at,
        endDate: b.ends_at,
        ...(b.venue && { location: { "@type": "Place", name: b.venue } }),
      })),
    }),
  };

  return (
    <>
      <TrackView event="view_package" params={{ item_id: c.id, item_name: c.name, item_type: "class" }} />
      <JsonLd data={courseLd} />
      <JsonLd data={breadcrumbLd([{ name: "Home", path: "/" }, { name: "Classes", path: "/classes" }, { name: c.name, path: `/classes/${c.slug}` }])} />
      <PageHero eyebrow="Class" title={c.name} intro={c.summary ?? undefined} />
      <Section>
        <div className="mx-auto grid max-w-5xl gap-10 md:grid-cols-2">
          <MediaImage media={classCover(c)} fill priority sizes="(min-width: 768px) 50vw, 100vw" wrapperClassName="aspect-[4/3] rounded-3xl" />
          <div className="space-y-6">
            {paragraphs(c.description_md).map((p) => <p key={p} className="text-lg">{p}</p>)}
            <p className="font-serif text-3xl text-heading">{priceFrom(c.fee_paise, "Fee")}</p>
            {c.duration_text && <p className="text-sm">Duration: {c.duration_text}</p>}
            {c.gives_certificate && <p className="text-sm font-semibold text-success">Certificate provided</p>}
          </div>
        </div>

        <div className="mx-auto mt-12 max-w-5xl space-y-10">
          {!!c.syllabus?.length && (
            <div>
              <h2 className="text-2xl text-heading">Syllabus</h2>
              <ol className="mt-3 list-decimal space-y-1 pl-6">{c.syllabus.map((s) => <li key={s}>{s}</li>)}</ol>
            </div>
          )}
          {!!c.what_to_bring?.length && (
            <div>
              <h2 className="text-2xl text-heading">What to bring</h2>
              <ul className="mt-3 list-disc space-y-1 pl-6">{c.what_to_bring.map((s) => <li key={s}>{s}</li>)}</ul>
            </div>
          )}
          <div>
            <h2 className="text-2xl text-heading">Upcoming batches</h2>
            {c.batches.length === 0 ? (
              <p className="mt-2 text-body-muted">New batch dates will be announced soon. Contact us to join the waitlist.</p>
            ) : (
              <div className="mt-3 grid gap-4 sm:grid-cols-2">
                {c.batches.map((b) => (
                  <Card key={b.id}>
                    <p className="font-semibold">{formatDateTime(b.starts_at)}</p>
                    {b.venue && <p className="text-sm text-body-muted">{b.venue}</p>}
                    <p className={`mt-1 text-sm font-semibold ${b.seats_left > 0 ? "text-success" : "text-danger"}`}>
                      {b.seats_left > 0 ? `${b.seats_left} seats left` : "Full: join the waitlist"}
                    </p>
                    <div className="mt-4">
                      <Button href={`/book?batch=${b.id}`}>{b.seats_left > 0 ? "Enrol" : "Join waitlist"}</Button>
                    </div>
                  </Card>
                ))}
              </div>
            )}
          </div>
        </div>
      </Section>
    </>
  );
}

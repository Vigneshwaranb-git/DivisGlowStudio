import { TrackView } from "@/components/track-view";
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Button, PageHero, Section } from "@/components/ui";
import { JsonLd, breadcrumbLd } from "@/components/json-ld";
import { MediaImage } from "@/components/media-image";
import { getService, getServices } from "@/lib/api";
import { formatRupees, paragraphs, priceFrom } from "@/lib/format";
import { Unavailable } from "@/components/unavailable";
import { site } from "@/lib/site";
import { serviceCover } from "@/lib/slots";

export const revalidate = 300;

type Props = { params: Promise<{ slug: string }> };

export async function generateStaticParams() {
  return (await getServices()).filter((s) => s.category === "bridal").map((s) => ({ slug: s.slug }));
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params;
  const r = await getService(slug);
  if (r.state !== "ok") return {};
  const s = r.data;
  return {
    title: s.seo_title ?? `${s.name} Bridal Package`,
    description: s.seo_description ?? s.short_desc ?? undefined,
    alternates: { canonical: `/bridal/${s.slug}` },
  };
}

export default async function PackagePage({ params }: Props) {
  const { slug } = await params;
  const r = await getService(slug);
  if (r.state === "missing") notFound();
  if (r.state === "down") return <Unavailable what="this package" />;
  const s = r.data;
  const price = priceFrom(s.base_price_paise, s.price_label ?? "From");

  const serviceLd = {
    "@context": "https://schema.org",
    "@type": "Service",
    name: s.name,
    description: s.short_desc ?? undefined,
    provider: { "@type": "BeautySalon", name: site.name, url: site.url },
    areaServed: "Salem, Tamil Nadu",
    ...(s.base_price_paise != null && {
      offers: { "@type": "Offer", priceCurrency: "INR", price: (s.base_price_paise / 100).toFixed(2) },
    }),
  };

  return (
    <>
      <TrackView event="view_package" params={{ item_id: s.id, item_name: s.name, value: s.base_price_paise != null ? s.base_price_paise / 100 : undefined }} />
      <JsonLd data={serviceLd} />
      <JsonLd data={breadcrumbLd([{ name: "Home", path: "/" }, { name: "Bridal", path: "/bridal" }, { name: s.name, path: `/bridal/${s.slug}` }])} />
      <PageHero eyebrow="Bridal package" title={s.name} intro={s.short_desc ?? undefined} />
      <Section>
        <div className="mx-auto grid max-w-5xl gap-10 md:grid-cols-2">
          <MediaImage media={serviceCover(s)} fill priority sizes="(min-width: 768px) 50vw, 100vw" wrapperClassName="aspect-[4/5] rounded-3xl" />
          <div className="space-y-6">
            {paragraphs(s.description_md).map((p) => <p key={p} className="text-lg">{p}</p>)}
            {price && <p className="font-serif text-3xl text-heading">{price}</p>}
            {s.duration_minutes && <p className="text-sm text-body-muted">Approx. {Math.round(s.duration_minutes / 60 * 10) / 10} hours</p>}
            {!!s.inclusions?.length && (
              <div>
                <h2 className="text-2xl text-heading">What&apos;s included</h2>
                <ul className="mt-2 list-disc space-y-1 pl-6">{s.inclusions.map((i) => <li key={i}>{i}</li>)}</ul>
              </div>
            )}
            {s.addons.length > 0 && (
              <div>
                <h2 className="text-2xl text-heading">Add-ons</h2>
                <ul className="mt-2 space-y-1">
                  {s.addons.map((a) => (
                    <li key={a.id} className="flex justify-between gap-4 border-b border-line py-1">
                      <span>{a.name}</span><span className="font-semibold">{formatRupees(a.price_paise)}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
            <Button href={`/book?service=${encodeURIComponent(s.slug)}`}>{s.booking_mode === "request" ? "Request your date" : "Book now"}</Button>
          </div>
        </div>
      </Section>
    </>
  );
}

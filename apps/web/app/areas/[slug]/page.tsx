import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { JsonLd, breadcrumbLd, faqLd, localBusinessLd } from "@/components/json-ld";
import { ServiceCard } from "@/components/service-card";
import { TrackView } from "@/components/track-view";
import { Unavailable } from "@/components/unavailable";
import { Button, PageHero, Section } from "@/components/ui";
import { getLocation, getLocations, getServices, getSettings } from "@/lib/api";
import { paragraphs, priceFrom } from "@/lib/format";
import { areaServedLd, locationDescription, locationPath, locationTitle } from "@/lib/locations";
import { instagramUrl, phoneNumber, whatsappHref } from "@/lib/settings";
import { serviceCover } from "@/lib/slots";

export const revalidate = 300;
// No generateStaticParams / dynamicParams=false: pages are created on demand and cached (a page the owner publishes
// later must appear without a rebuild).

type Props = { params: Promise<{ slug: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params;
  const r = await getLocation(slug);
  if (r.state !== "ok") return { robots: { index: false } };
  const l = r.data;
  return {
    title: locationTitle(l.town, l.seo_title),
    description: locationDescription(l.town, l.intro, l.seo_description),
    alternates: { canonical: locationPath(l.slug) },
    openGraph: { type: "website", url: locationPath(l.slug) },
  };
}

export default async function LocationPage({ params }: Props) {
  const { slug } = await params;
  const r = await getLocation(slug);
  if (r.state === "missing") notFound();
  if (r.state === "down") return <Unavailable what="this page" />;
  const l = r.data;

  const [services, settings, all] = await Promise.all([getServices(), getSettings(), getLocations()]);
  const packages = services.filter((s) => s.category === "bridal").slice(0, 3);
  const others = all.filter((o) => o.slug !== l.slug);
  const wa = whatsappHref(settings, `Hi! I'd like to know about bridal makeup in ${l.town}.`);
  const tel = phoneNumber(settings);

  const business = {
    ...localBusinessLd(settings),
    "@id": `${locationPath(l.slug)}#business`,
    areaServed: areaServedLd(l.town),
    url: locationPath(l.slug),
  };

  return (
    <>
      <TrackView event="view_package" params={{ item_id: `area:${l.slug}`, item_name: `Bridal makeup in ${l.town}`, item_type: "location" }} />
      <JsonLd data={business} />
      <JsonLd data={breadcrumbLd([{ name: "Home", path: "/" }, { name: `Bridal makeup in ${l.town}`, path: locationPath(l.slug) }])} />
      {l.faqs.length > 0 && <JsonLd data={faqLd(l.faqs)} />}

      <PageHero eyebrow={`Serving ${l.town}`} title={l.headline || `Bridal makeup artist in ${l.town}`} intro={l.intro} />

      <Section>
        <div className="mx-auto max-w-3xl space-y-5 text-lg text-body">
          {paragraphs(l.body).map((p) => (
            <p key={p}>{p}</p>
          ))}
          {l.travel_note && (
            <div className="rounded-2xl border border-line bg-surface p-5 text-base">
              <h2 className="mb-2 text-xl text-heading">Getting to you</h2>
              {paragraphs(l.travel_note).map((p) => (
                <p key={p}>{p}</p>
              ))}
            </div>
          )}
        </div>
      </Section>

      {packages.length > 0 && (
        <Section tone="blush" eyebrow="Bridal" title={`Bridal packages for ${l.town} weddings`}>
          <div className="mx-auto grid max-w-5xl gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {packages.map((s) => (
              <ServiceCard
                key={s.id}
                title={s.name}
                short={s.short_desc}
                href={`/bridal/${s.slug}`}
                price={priceFrom(s.base_price_paise, s.price_label ?? "From")}
                image={serviceCover(s)}
              />
            ))}
          </div>
        </Section>
      )}

      {l.faqs.length > 0 && (
        <Section title={`Questions from ${l.town} brides`}>
          <div className="mx-auto max-w-3xl space-y-3">
            {l.faqs.map((f) => (
              <details key={f.q} className="rounded-2xl bg-surface p-5 shadow-sm">
                <summary className="cursor-pointer font-semibold text-heading">{f.q}</summary>
                <p className="mt-3 text-body-muted">{f.a}</p>
              </details>
            ))}
          </div>
        </Section>
      )}

      <section className="bg-plum text-ivory">
        <div className="mx-auto max-w-4xl px-4 py-16 text-center">
          <h2 className="text-3xl md:text-4xl">Planning a wedding in {l.town}?</h2>
          <p className="mt-3 text-ivory/80">Check your date and book a bridal trial.</p>
          <div className="mt-8 flex flex-wrap justify-center gap-4">
            <Button href="/book" variant="gold">Book Now</Button>
            {wa && (
              <Button href={wa} external variant="outline">
                <span className="text-ivory">WhatsApp us</span>
              </Button>
            )}
            {tel && (
              <Button href={`tel:${tel}`} variant="outline">
                <span className="text-ivory">Call us</span>
              </Button>
            )}
            <Button href={instagramUrl(settings)} external variant="outline">
              <span className="text-ivory">Message on Instagram</span>
            </Button>
          </div>
        </div>
      </section>

      {others.length > 0 && (
        <nav aria-label="Other areas we serve" className="mx-auto max-w-4xl px-4 py-12 text-center">
          <h2 className="mb-4 text-2xl text-heading">Also serving</h2>
          <ul className="flex flex-wrap justify-center gap-3">
            {others.map((o) => (
              <li key={o.slug}>
                <Link href={locationPath(o.slug)} className="inline-flex min-h-11 items-center rounded-full border border-gold px-5 text-sm font-semibold text-heading hover:bg-surface-hi">
                  Bridal makeup in {o.town}
                </Link>
              </li>
            ))}
          </ul>
        </nav>
      )}
    </>
  );
}

import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Button, PageHero, Section } from "@/components/ui";
import { JsonLd, breadcrumbLd } from "@/components/json-ld";
import { bridalPackages, formatPrice } from "@/lib/content";
import { site } from "@/lib/site";

type Props = { params: Promise<{ slug: string }> };

export function generateStaticParams() {
  return bridalPackages.map((p) => ({ slug: p.slug }));
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params;
  const p = bridalPackages.find((x) => x.slug === slug);
  if (!p) return {};
  return { title: `${p.name} Bridal Package`, description: p.short, alternates: { canonical: `/bridal/${p.slug}` } };
}

export default async function PackagePage({ params }: Props) {
  const { slug } = await params;
  const p = bridalPackages.find((x) => x.slug === slug);
  if (!p) notFound();
  const price = formatPrice(p.pricePaise);

  const serviceLd = {
    "@context": "https://schema.org",
    "@type": "Service",
    name: p.name,
    description: p.short,
    provider: { "@type": "BeautySalon", name: site.name, url: site.url },
    areaServed: "Salem, Tamil Nadu",
  };

  return (
    <>
      <JsonLd data={serviceLd} />
      <JsonLd
        data={breadcrumbLd([
          { name: "Home", path: "/" },
          { name: "Bridal", path: "/bridal" },
          { name: p.name, path: `/bridal/${p.slug}` },
        ])}
      />
      <PageHero eyebrow="Bridal package" title={p.name} intro={p.short} />
      <Section>
        <div className="mx-auto max-w-3xl space-y-6">
          <p className="text-lg">{p.description}</p>
          {price && <p className="font-serif text-3xl text-plum">{price}</p>}
          {p.inclusions.length > 0 && (
            <ul className="list-disc space-y-1 pl-6">
              {p.inclusions.map((i) => <li key={i}>{i}</li>)}
            </ul>
          )}
          <Button href="/book">Book a bridal trial</Button>
        </div>
      </Section>
    </>
  );
}

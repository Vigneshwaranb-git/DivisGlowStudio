import type { Metadata } from "next";
import { PageHero, Section } from "@/components/ui";
import { ServiceCard } from "@/components/service-card";
import { JsonLd, breadcrumbLd } from "@/components/json-ld";
import { getServices } from "@/lib/api";
import { priceFrom } from "@/lib/format";
import { serviceCover } from "@/lib/slots";

export const revalidate = 300;

export const metadata: Metadata = {
  title: "Bridal Makeup Packages in Salem",
  description: "Bridal makeup packages in Salem by Divi's Glow Studio. Book a bridal trial.",
  alternates: { canonical: "/bridal" },
};

export default async function BridalPage() {
  const packages = (await getServices()).filter((s) => s.category === "bridal");
  return (
    <>
      <JsonLd data={breadcrumbLd([{ name: "Home", path: "/" }, { name: "Bridal", path: "/bridal" }])} />
      <PageHero eyebrow="Bridal" title="Bridal makeup packages" intro="Your wedding look, planned from trial to touch-up." />
      <Section>
        {packages.length === 0 ? (
          <p className="text-center text-body-muted">Our bridal packages are being finalised. Contact us for a personalised quote.</p>
        ) : (
          <div className="grid gap-6 md:grid-cols-3">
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
        )}
      </Section>
    </>
  );
}

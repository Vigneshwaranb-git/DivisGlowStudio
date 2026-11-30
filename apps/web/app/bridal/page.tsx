import type { Metadata } from "next";
import { PageHero, Section } from "@/components/ui";
import { ServiceCard } from "@/components/service-card";
import { JsonLd, breadcrumbLd } from "@/components/json-ld";
import { bridalPackages } from "@/lib/content";

export const metadata: Metadata = {
  title: "Bridal Makeup Packages in Salem",
  description: "Bridal makeup packages in Salem by Divi's Glow Studio. Book a bridal trial.",
  alternates: { canonical: "/bridal" },
};

export default function BridalPage() {
  return (
    <>
      <JsonLd data={breadcrumbLd([{ name: "Home", path: "/" }, { name: "Bridal", path: "/bridal" }])} />
      <PageHero eyebrow="Bridal" title="Bridal makeup packages" intro="Your wedding look, planned from trial to touch-up." />
      <Section>
        <div className="grid gap-6 md:grid-cols-3">
          {bridalPackages.map((p) => <ServiceCard key={p.slug} s={p} />)}
        </div>
      </Section>
    </>
  );
}

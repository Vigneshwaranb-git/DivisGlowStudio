import type { Metadata } from "next";
import { Button, Card, PageHero, Section } from "@/components/ui";
import { otherServices, formatPrice } from "@/lib/content";

export const metadata: Metadata = {
  title: "Party Makeup & Saree Draping in Salem",
  description: "Party and occasion makeup, bridesmaid looks and professional saree draping and pleating in Salem.",
  alternates: { canonical: "/services" },
};

export default function ServicesPage() {
  return (
    <>
      <PageHero eyebrow="Services" title="Party makeup & saree draping" intro="Beautifully finished for every occasion." />
      <Section>
        <div className="grid gap-6 md:grid-cols-2">
          {otherServices.map((s) => (
            <div key={s.slug} id={s.slug}>
              <Card className="h-full">
                <h2 className="text-2xl text-plum">{s.name}</h2>
                <p className="mt-2 text-ink-muted">{s.description}</p>
                {formatPrice(s.pricePaise) && <p className="mt-3 font-semibold text-plum">{formatPrice(s.pricePaise)}</p>}
                <div className="mt-5"><Button href="/book">Book now</Button></div>
              </Card>
            </div>
          ))}
        </div>
      </Section>
    </>
  );
}

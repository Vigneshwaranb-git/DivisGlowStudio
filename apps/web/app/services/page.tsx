import type { Metadata } from "next";
import { Button, Card, PageHero, Section } from "@/components/ui";
import { MediaImage } from "@/components/media-image";
import { getServices } from "@/lib/api";
import { paragraphs, priceFrom } from "@/lib/format";
import { serviceCover } from "@/lib/slots";

export const revalidate = 300;

export const metadata: Metadata = {
  title: "Party Makeup & Saree Draping in Salem",
  description: "Party and occasion makeup, bridesmaid looks and professional saree draping and pleating in Salem.",
  alternates: { canonical: "/services" },
};

const GROUPS = [
  { slug: "party", title: "Party & occasion makeup" },
  { slug: "saree-draping", title: "Saree draping & pleating" },
];

export default async function ServicesPage() {
  const services = await getServices();
  return (
    <>
      <PageHero eyebrow="Services" title="Party makeup & saree draping" intro="Beautifully finished for every occasion." />
      <Section>
        <div className="space-y-16">
          {GROUPS.map((g) => {
            const list = services.filter((s) => s.category === g.slug);
            return (
              <div key={g.slug} id={g.slug}>
                <h2 className="mb-6 text-3xl text-heading">{g.title}</h2>
                {list.length === 0 ? (
                  <p className="text-body-muted">Details and pricing coming soon. Contact us to enquire.</p>
                ) : (
                  <div className="grid gap-6 md:grid-cols-2">
                    {list.map((s) => (
                      <Card key={s.id} className="overflow-hidden p-0">
                        <MediaImage media={serviceCover(s)} fill sizes="(min-width: 768px) 50vw, 100vw" wrapperClassName="aspect-[16/9]" />
                        <div className="p-6">
                          <h3 className="text-2xl text-heading">{s.name}</h3>
                          {paragraphs(s.description_md ?? s.short_desc).map((p) => <p key={p} className="mt-2 text-body-muted">{p}</p>)}
                          {priceFrom(s.base_price_paise, s.price_label ?? "From") && (
                            <p className="mt-3 font-semibold text-heading">{priceFrom(s.base_price_paise, s.price_label ?? "From")}</p>
                          )}
                          <div className="mt-5"><Button href={`/book?service=${encodeURIComponent(s.slug)}`}>Book now</Button></div>
                        </div>
                      </Card>
                    ))}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </Section>
    </>
  );
}

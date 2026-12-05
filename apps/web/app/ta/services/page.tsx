import { MediaImage } from "@/components/media-image";
import { TamilPage, tamilMeta } from "@/components/tamil";
import { Button, Card, PageHero, Section } from "@/components/ui";
import { getServices, getTamil } from "@/lib/api";
import { paragraphs, priceFrom } from "@/lib/format";
import { pick, ta } from "@/lib/i18n";
import { serviceCover } from "@/lib/slots";

export const revalidate = 300;
export const metadata = tamilMeta("/ta/services", ta("services.title"), ta("services.intro"));

export default async function TamilServices() {
  const [services, tr] = await Promise.all([getServices(), getTamil()]);
  const groups = [
    { slug: "party", title: ta("services.party") },
    { slug: "saree-draping", title: ta("services.saree") },
  ];
  return (
    <TamilPage>
      <PageHero eyebrow={ta("services.eyebrow")} title={ta("services.title")} intro={ta("services.intro")} />
      <Section>
        <div className="space-y-16">
          {groups.map((g) => {
            const list = services.filter((s) => s.category === g.slug);
            return (
              <div key={g.slug} id={g.slug}>
                <h2 className="mb-6 text-3xl text-heading">{g.title}</h2>
                {list.length === 0 ? (
                  <p className="text-body-muted">{ta("services.empty")}</p>
                ) : (
                  <div className="grid gap-6 md:grid-cols-2">
                    {list.map((s) => (
                      <Card key={s.id} className="overflow-hidden p-0">
                        <MediaImage media={serviceCover(s)} fill sizes="(min-width: 768px) 50vw, 100vw" wrapperClassName="aspect-[16/9]" />
                        <div className="p-6">
                          <h3 className="text-2xl text-heading">{pick(tr, "service", s.id, "name", s.name)}</h3>
                          {paragraphs(pick(tr, "service", s.id, "short_desc", s.description_md ?? s.short_desc)).map((p) => <p key={p} className="mt-2 text-body-muted">{p}</p>)}
                          {priceFrom(s.base_price_paise, s.price_label ?? ta("price.from")) && (
                            <p className="mt-3 font-semibold text-heading">{priceFrom(s.base_price_paise, s.price_label ?? ta("price.from"))}</p>
                          )}
                          <div className="mt-5"><Button href={`/book?service=${encodeURIComponent(s.slug)}`}>{ta("btn.book_short")}</Button></div>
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
    </TamilPage>
  );
}

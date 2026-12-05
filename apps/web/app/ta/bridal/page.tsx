import { ServiceCard } from "@/components/service-card";
import { TamilPage, tamilMeta } from "@/components/tamil";
import { PageHero, Section } from "@/components/ui";
import { getServices, getTamil } from "@/lib/api";
import { priceFrom } from "@/lib/format";
import { pick, ta } from "@/lib/i18n";
import { serviceCover } from "@/lib/slots";

export const revalidate = 300;
export const metadata = tamilMeta("/ta/bridal", ta("bridal.title"), ta("bridal.intro"));

export default async function TamilBridal() {
  const [all, tr] = await Promise.all([getServices(), getTamil()]);
  const packages = all.filter((s) => s.category === "bridal");
  return (
    <TamilPage>
      <PageHero eyebrow={ta("bridal.eyebrow")} title={ta("bridal.title")} intro={ta("bridal.intro")} />
      <Section>
        {packages.length === 0 ? (
          <p className="text-center text-body-muted">{ta("bridal.empty")}</p>
        ) : (
          <div className="grid gap-6 md:grid-cols-3">
            {packages.map((s) => (
              <ServiceCard
                key={s.id}
                title={pick(tr, "service", s.id, "name", s.name)}
                short={pick(tr, "service", s.id, "short_desc", s.short_desc)}
                href={`/bridal/${s.slug}`}
                price={priceFrom(s.base_price_paise, s.price_label ?? ta("price.from"))}
                image={serviceCover(s)}
              />
            ))}
          </div>
        )}
      </Section>
    </TamilPage>
  );
}

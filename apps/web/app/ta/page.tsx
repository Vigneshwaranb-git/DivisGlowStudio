import { Hero } from "@/components/hero";
import { PleatDemo } from "@/components/pleat-demo";
import { JsonLd, localBusinessLd } from "@/components/json-ld";
import { Reveal } from "@/components/reveal";
import { ServiceCard } from "@/components/service-card";
import { TamilPage, tamilMeta } from "@/components/tamil";
import { Button, Section } from "@/components/ui";
import { getClasses, getFaqs, getServices, getSettings, getTamil } from "@/lib/api";
import { priceFrom } from "@/lib/format";
import { pick, ta } from "@/lib/i18n";
import { instagramUrl, phoneNumber, whatsappHref } from "@/lib/settings";
import { heroSlot, serviceCover } from "@/lib/slots";
import type { Service } from "@/lib/types";

export const revalidate = 300;
export const metadata = tamilMeta("/ta", `${ta("home.headline")}`, ta("home.tagline"));

const minPrice = (list: Service[]) => {
  const prices = list.map((s) => s.base_price_paise).filter((p): p is number => p != null);
  return prices.length ? Math.min(...prices) : null;
};

export default async function TamilHome() {
  const [settings, services, classes, faqs, tr] = await Promise.all([getSettings(), getServices(), getClasses(), getFaqs(), getTamil()]);
  const by = (c: string) => services.filter((s) => s.category === c);
  const wa = whatsappHref(settings, ta("home.wa_message"));
  const tel = phoneNumber(settings);
  const from = ta("price.from");
  const signature = [
    { title: ta("home.bridal.title"), short: ta("home.bridal.short"), href: "/ta/bridal", price: priceFrom(minPrice(by("bridal")), from), image: serviceCover({ cover_url: null, category: "bridal", name: "Bridal makeup" }) },
    { title: ta("home.party.title"), short: ta("home.party.short"), href: "/ta/services#party", price: priceFrom(minPrice(by("party")), from), image: serviceCover({ cover_url: null, category: "party", name: "Party makeup" }) },
    { title: ta("home.saree.title"), short: ta("home.saree.short"), href: "/ta/services#saree-draping", price: priceFrom(minPrice(by("saree-draping")), from), image: serviceCover({ cover_url: null, category: "saree-draping", name: "Saree draping" }) },
    { title: ta("home.classes.title"), short: ta("home.classes.short"), href: "/ta/classes", price: classes.length ? priceFrom(Math.min(...classes.map((c) => c.fee_paise)), ta("price.fee")) : null, image: serviceCover({ cover_url: null, category: "classes", name: "Classes" }) },
  ];
  const steps = [1, 2, 3, 4] as const;
  return (
    <TamilPage>
      <JsonLd data={{ ...localBusinessLd(settings), inLanguage: "ta-IN" }} />
      <Hero
        video={heroSlot(settings)}
        headline={ta("home.headline")}
        subheadline={ta("home.tagline")}
        whatsapp={wa}
        bookHref="/book"
        classesHref="/ta/classes"
        labels={{ place: ta("hero.place"), book: ta("hero.book"), join: ta("hero.class"), chat: ta("hero.chat"), whatsapp: ta("hero.whatsapp") }}
      />
      <Section eyebrow={ta("home.what_we_do")} title={ta("home.signature")}>
        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
          {signature.map((s, i) => (
            <Reveal key={s.title} delay={i * 0.08}>
              <ServiceCard {...s} />
            </Reveal>
          ))}
        </div>
      </Section>
      <PleatDemo
        lang="ta"
        bookHref="/book"
        copy={{
          eyebrow: ta("pleat.eyebrow"),
          title: ta("pleat.title"),
          intro: ta("pleat.intro"),
          group: ta("pleat.group"),
          labels: { loose: ta("pleat.loose"), soft: ta("pleat.soft"), box: ta("pleat.box") },
          texts: { loose: ta("pleat.loose.text"), soft: ta("pleat.soft.text"), box: ta("pleat.box.text") },
          cta: ta("pleat.cta"),
          note: ta("pleat.note"),
        }}
      />
      <Section tone="blush" title={ta("home.how")}>
        <ol className="mx-auto grid max-w-5xl gap-6 md:grid-cols-4">
          {steps.map((n) => (
            <li key={n} className="rounded-2xl bg-surface p-6 text-center">
              <p className="font-sans text-3xl font-semibold tabular-nums text-heading" aria-hidden>{`0${n}`}</p>
              <h3 className="mt-2 text-xl text-heading">{ta(`home.step${n}.title`)}</h3>
              <p className="mt-2 text-body-muted">{ta(`home.step${n}.text`)}</p>
            </li>
          ))}
        </ol>
      </Section>
      {faqs.length > 0 && (
        <Section title={ta("home.faq_title")}>
          <div className="mx-auto max-w-3xl space-y-3">
            {faqs.slice(0, 4).map((f) => (
              <details key={f.id} className="rounded-2xl bg-surface p-5">
                <summary className="cursor-pointer font-semibold text-heading">{pick(tr, "faq", f.id, "question", f.question)}</summary>
                <p className="mt-3 text-body-muted">{pick(tr, "faq", f.id, "answer_md", f.answer_md)}</p>
              </details>
            ))}
          </div>
          <div className="mt-6 text-center"><Button href="/ta/faq" variant="outline">{ta("home.faq_more")}</Button></div>
        </Section>
      )}
      <section className="bg-plum text-ivory">
        <div className="mx-auto max-w-4xl px-4 py-16 text-center">
          <h2 className="text-3xl md:text-5xl">{ta("home.cta_title")}</h2>
          <p className="mt-3 text-ivory/80">{ta("home.cta_text")}</p>
          <div className="mt-8 flex flex-wrap justify-center gap-4">
            <Button href="/book" variant="gold">{ta("btn.book")}</Button>
            {wa && <Button href={wa} external variant="outline"><span className="text-ivory">{ta("btn.whatsapp")}</span></Button>}
            {tel && <Button href={`tel:${tel}`} variant="outline"><span className="text-ivory">{ta("btn.call")}</span></Button>}
            <Button href={instagramUrl(settings)} external variant="outline"><span className="text-ivory">{ta("btn.instagram")}</span></Button>
          </div>
        </div>
      </section>
    </TamilPage>
  );
}

import { Star } from "lucide-react";
import { BeforeAfterSlider } from "@/components/before-after";
import { Hero } from "@/components/hero";
import { CountUp } from "@/components/count-up";
import { InstagramFeed } from "@/components/instagram-feed";
import { Marquee } from "@/components/marquee";
import { JsonLd, faqLd, localBusinessLd } from "@/components/json-ld";
import { MediaImage } from "@/components/media-image";
import { Reveal } from "@/components/reveal";
import { ServiceCard } from "@/components/service-card";
import { Button, Card, Section } from "@/components/ui";
import { getClasses, getFaqs, getGallery, getInstagram, getServices, getSettings, getTestimonials } from "@/lib/api";
import { formatDate, priceFrom } from "@/lib/format";
import { instagramUrl, phoneNumber, whatsappHref } from "@/lib/settings";
import { site } from "@/lib/site";
import { beforeAfterSlots, featureImages, serviceCover } from "@/lib/slots";
import type { Service } from "@/lib/types";

export const revalidate = 300;

const HOW_IT_WORKS = [
  { title: "Choose", text: "Pick the look or class that suits you." },
  { title: "Book a trial", text: "Share your date and details with us." },
  { title: "Pay advance", text: "Secure your date with a small advance." },
  { title: "Glow", text: "Relax. We take care of the rest on your day." },
];

const minPrice = (list: Service[]) => {
  const prices = list.map((s) => s.base_price_paise).filter((p): p is number => p != null);
  return prices.length ? Math.min(...prices) : null;
};

export default async function HomePage() {
  const [settings, services, classes, testimonials, faqs, instagram, pairs] = await Promise.all([
    getSettings(),
    getServices(),
    getClasses(),
    getTestimonials(),
    getFaqs(),
    getInstagram(6),
    getGallery({ beforeOnly: true, pageSize: 3 }),
  ]);

  const bridal = services.filter((s) => s.category === "bridal");
  const featured = [...bridal].sort((a, b) => Number(b.is_featured) - Number(a.is_featured)).slice(0, 3);
  const party = services.filter((s) => s.category === "party");
  const saree = services.filter((s) => s.category === "saree-draping");
  const upcoming = classes.flatMap((c) => c.batches.map((b) => ({ c, b }))).slice(0, 3);
  const looks = beforeAfterSlots(pairs.items);
  const features = featureImages();
  const wa = whatsappHref(settings, "Hi! I'd like to check bridal date availability.");
  const tel = phoneNumber(settings);

  const signature = [
    { title: "Bridal Makeup", short: "From engagement to reception, every look planned with you.", href: "/bridal", price: priceFrom(minPrice(bridal)), image: serviceCover({ cover_url: null, category: "bridal", name: "Bridal makeup" }) },
    { title: "Party & Occasion", short: "Makeup for bridesmaids, family and functions.", href: "/services#party", price: priceFrom(minPrice(party)), image: serviceCover({ cover_url: null, category: "party", name: "Party makeup" }) },
    { title: "Saree Draping", short: "Saree draping and pleating for your event.", href: "/services#saree-draping", price: priceFrom(minPrice(saree)), image: serviceCover({ cover_url: null, category: "saree-draping", name: "Saree draping" }) },
    { title: "Classes", short: "Learn saree pleating and draping hands-on.", href: "/classes", price: classes.length ? priceFrom(Math.min(...classes.map((c) => c.fee_paise)), "Fee") : null, image: serviceCover({ cover_url: null, category: "classes", name: "Classes" }) },
  ];

  return (
    <>
      <JsonLd data={localBusinessLd(settings)} />
      <Hero
        headline={settings.hero?.headline ?? "Bridal makeup & saree artistry in Salem"}
        subheadline={settings.hero?.subheadline ?? site.tagline}
        whatsapp={wa}
      />

      <Marquee label="What we do" items={["Bridal makeup", "Party & occasion", "Saree draping", "Saree pleating classes"]} />

      {!!settings.stats?.length && (
        <div className="border-y border-line bg-surface">
          <dl className="mx-auto grid max-w-6xl grid-cols-2 gap-6 px-4 py-8 text-center md:grid-cols-4">
            {settings.stats.map((s) => (
              <div key={s.label}>
                <dt className="text-sm text-body-muted">{s.label}</dt>
                <dd className="font-sans text-3xl font-bold text-heading">
                  <CountUp value={s.value} />
                </dd>
              </div>
            ))}
          </dl>
        </div>
      )}

      <Section eyebrow="What we do" title="Signature services">
        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
          {signature.map((s, i) => (
            <Reveal key={s.title} delay={i * 0.08}>
              <ServiceCard {...s} number={String(i + 1).padStart(2, "0")} />
            </Reveal>
          ))}
        </div>
      </Section>

      {featured.length > 0 && (
        <Section tone="blush" eyebrow="Bridal" title="Bridal packages" intro="Packages designed around your day.">
          <div className="grid gap-6 md:grid-cols-3">
            {featured.map((s, i) => (
              <Reveal key={s.id} delay={i * 0.1}>
                <ServiceCard
                  title={s.name}
                  short={s.short_desc}
                  href={`/bridal/${s.slug}`}
                  price={priceFrom(s.base_price_paise, s.price_label ?? "From")}
                  image={serviceCover(s)}
                />
              </Reveal>
            ))}
          </div>
        </Section>
      )}

      {looks.length > 0 && (
        <Section eyebrow="The difference" title="Before & after" intro="Drag the slider to see the transformation.">
          <Reveal>
            <Reveal variant="zoom">
              <BeforeAfterSlider looks={looks} />
            </Reveal>
          </Reveal>
        </Section>
      )}

      <Section tone="blush" eyebrow="Our craft" title="Every detail, considered">
        <div className="grid gap-6 md:grid-cols-3">
          {[
            { m: features.makeup, t: "Makeup artistry", d: "Skin-first prep and long-lasting finish." },
            { m: features.hair, t: "Bridal hair", d: "Hairstyling and floral finishing." },
            { m: features.pleats, t: "Saree pleating", d: "Neat pleats and a secure drape." },
          ].map((f, i) => (
            <Reveal key={f.t} delay={i * 0.08}>
              <figure>
                <MediaImage media={f.m} fill sizes="(min-width: 768px) 33vw, 100vw" wrapperClassName="depth-img aspect-[4/3] rounded-2xl" />
                <figcaption className="mt-3 text-center">
                  <span className="font-serif text-xl text-heading">{f.t}</span>
                  <span className="block text-sm text-body-muted">{f.d}</span>
                </figcaption>
              </figure>
            </Reveal>
          ))}
        </div>
      </Section>

      {upcoming.length > 0 && (
        <Section eyebrow="Learn with us" title="Upcoming classes">
          <div className="grid gap-6 md:grid-cols-3">
            {upcoming.map(({ c, b }) => (
              <Card key={b.id}>
                <h3 className="text-xl text-heading">{c.name}</h3>
                <p className="mt-2 text-sm text-body-muted">{formatDate(b.starts_at)}</p>
                <p className={`mt-1 text-sm font-semibold ${b.seats_left > 0 ? "text-success" : "text-danger"}`}>
                  {b.seats_left > 0 ? `${b.seats_left} seats left` : "Full: join the waitlist"}
                </p>
                <p className="mt-1 text-sm">{priceFrom(b.fee_paise, "Fee")}</p>
                <div className="mt-4"><Button href={`/classes/${c.slug}`}>{b.seats_left > 0 ? "Enrol" : "Waitlist"}</Button></div>
              </Card>
            ))}
          </div>
        </Section>
      )}

      {testimonials.length > 0 && (
        <Section tone="blush" eyebrow="Kind words" title="Loved by our brides">
          <ul className="-mx-4 flex snap-x snap-mandatory gap-4 overflow-x-auto px-4 pb-4 md:mx-0 md:grid md:grid-cols-3 md:overflow-visible md:px-0">
            {testimonials.slice(0, 8).map((t) => (
              <li key={t.id} className="w-[85%] shrink-0 snap-center md:w-auto">
                <Card className="h-full">
                  <div className="flex gap-1 text-gold" role="img" aria-label={`${t.rating} out of 5 stars`}>
                    {Array.from({ length: t.rating }).map((_, i) => <Star key={i} className="size-4 fill-current" aria-hidden />)}
                  </div>
                  <p className="mt-3">{t.body}</p>
                  <p className="mt-4 text-sm font-semibold text-heading">{t.customer_name}</p>
                </Card>
              </li>
            ))}
          </ul>
          <div className="mt-6 text-center"><Button href="/reviews" variant="outline">See all reviews</Button></div>
        </Section>
      )}

      <InstagramFeed feed={instagram} settings={settings} limit={6} />

      <Section tone="blush" eyebrow="Simple" title="How it works">
        <ol className="grid gap-6 md:grid-cols-4">
          {HOW_IT_WORKS.map((s, i) => (
            <li key={s.title}>
              <Reveal delay={i * 0.08}>
                <span aria-hidden className="font-sans text-4xl font-semibold tabular-nums text-heading">{String(i + 1).padStart(2, "0")}</span>
                <h3 className="mt-1 text-xl text-heading">{s.title}</h3>
                <p className="mt-1 text-sm text-body-muted">{s.text}</p>
              </Reveal>
            </li>
          ))}
        </ol>
      </Section>

      {faqs.length > 0 && (
        <>
          <JsonLd data={faqLd(faqs.slice(0, 4).map((f) => ({ q: f.question, a: f.answer_md })))} />
          <Section title="Questions, answered">
            <div className="mx-auto max-w-3xl space-y-3">
              {faqs.slice(0, 4).map((f) => (
                <details key={f.id} className="rounded-2xl bg-surface p-5">
                  <summary className="cursor-pointer font-semibold text-heading">{f.question}</summary>
                  <p className="mt-3 text-body-muted">{f.answer_md}</p>
                </details>
              ))}
            </div>
            <div className="mt-6 text-center"><Button href="/faq" variant="outline">More questions</Button></div>
          </Section>
        </>
      )}

      <section className="bg-plum text-ivory">
        <div className="mx-auto max-w-4xl px-4 py-16 text-center">
          <h2 className="text-3xl md:text-5xl">Dates fill fast this wedding season</h2>
          <p className="mt-3 text-ivory/80">Reserve your date and book a bridal trial today.</p>
          <div className="mt-8 flex flex-wrap justify-center gap-4">
            <Button href="/book" variant="gold">Book Now</Button>
            {wa && <Button href={wa} external variant="outline"><span className="text-ivory">WhatsApp us</span></Button>}
            {tel && <Button href={`tel:${tel}`} variant="outline"><span className="text-ivory">Call us</span></Button>}
            <Button href={instagramUrl(settings)} external variant="outline"><span className="text-ivory">Message on Instagram</span></Button>
          </div>
        </div>
      </section>
    </>
  );
}

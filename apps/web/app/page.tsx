import { Button, Card, Section } from "@/components/ui";
import { Reveal } from "@/components/reveal";
import { ServiceCard } from "@/components/service-card";
import { JsonLd, faqLd, localBusinessLd } from "@/components/json-ld";
import { bridalPackages, classes, faqs, formatPrice, howItWorks, otherServices, stats, testimonials } from "@/lib/content";
import { whatsappLink } from "@/lib/site";
import { Star } from "lucide-react";

export default function HomePage() {
  const wa = whatsappLink("Hi! I'd like to check bridal date availability.");
  const upcoming = classes.flatMap((c) => c.batches.map((b) => ({ c, b }))).slice(0, 3);

  return (
    <>
      <JsonLd data={localBusinessLd} />

      {/* Hero */}
      <section className="relative overflow-hidden bg-gradient-to-b from-blush/60 to-ivory">
        <div className="mx-auto max-w-6xl px-4 py-24 text-center md:py-36">
          <p className="text-sm font-semibold uppercase tracking-widest text-plum/70">Salem, Tamil Nadu</p>
          <h1 className="mx-auto mt-4 max-w-4xl text-4xl text-plum md:text-6xl">
            Bridal makeup &amp; saree artistry in Salem
          </h1>
          <div className="mx-auto mt-6 h-px w-20 bg-gold" aria-hidden />
          <p className="mx-auto mt-6 max-w-xl text-lg text-ink-muted">
            Your day. Your glow. We&apos;ll take care of the rest.
          </p>
          <div className="mt-10 flex flex-wrap justify-center gap-4">
            <Button href="/book">Book Bridal Trial</Button>
            <Button href="/classes" variant="outline">Join a Class</Button>
          </div>
        </div>
      </section>

      {stats.length > 0 && (
        <div className="border-y border-gold-light/60 bg-white">
          <dl className="mx-auto grid max-w-6xl grid-cols-2 gap-6 px-4 py-8 text-center md:grid-cols-4">
            {stats.map((s) => (
              <div key={s.label}>
                <dt className="text-sm text-ink-muted">{s.label}</dt>
                <dd className="font-serif text-3xl font-bold text-plum">{s.value}</dd>
              </div>
            ))}
          </dl>
        </div>
      )}

      <Section eyebrow="What we do" title="Signature services">
        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { slug: "bridal", name: "Bridal Makeup", short: "From engagement to reception, every look planned with you.", href: "/bridal", pricePaise: bridalPackages.map((p) => p.pricePaise).find((p) => p != null) ?? null },
            ...otherServices.map((s) => ({ slug: s.slug, name: s.name, short: s.short, href: s.href, pricePaise: s.pricePaise })),
            { slug: "classes", name: "Classes", short: "Learn saree pleating and draping hands-on.", href: "/classes", pricePaise: classes[0]?.feePaise ?? null },
          ].map((s, i) => (
            <Reveal key={s.slug} delay={i * 0.08}>
              <ServiceCard s={{ ...s, description: "", inclusions: [] }} />
            </Reveal>
          ))}
        </div>
      </Section>

      <Section tone="blush" eyebrow="Bridal" title="Bridal packages" intro="Three ways to be the bride you imagined.">
        <div className="grid gap-6 md:grid-cols-3">
          {bridalPackages.map((p, i) => (
            <Reveal key={p.slug} delay={i * 0.1}>
              <ServiceCard s={p} />
            </Reveal>
          ))}
        </div>
      </Section>

      {upcoming.length > 0 && (
        <Section eyebrow="Learn with us" title="Upcoming classes">
          <div className="grid gap-6 md:grid-cols-3">
            {upcoming.map(({ c, b }) => (
              <Card key={c.slug + b.startsAt}>
                <h3 className="text-xl text-plum">{c.name}</h3>
                <p className="mt-2 text-sm text-ink-muted">
                  {new Date(b.startsAt).toLocaleDateString("en-IN", { dateStyle: "long", timeZone: "Asia/Kolkata" })}
                </p>
                <p className="mt-1 text-sm font-semibold text-success">{b.seatsLeft} seats left</p>
                {formatPrice(c.feePaise, "Fee") && <p className="mt-1 text-sm">{formatPrice(c.feePaise, "Fee")}</p>}
                <div className="mt-4"><Button href={`/classes/${c.slug}`}>Enrol</Button></div>
              </Card>
            ))}
          </div>
        </Section>
      )}

      {testimonials.length > 0 && (
        <Section tone="blush" eyebrow="Kind words" title="Loved by our brides">
          <div className="grid gap-6 md:grid-cols-3">
            {testimonials.slice(0, 6).map((t) => (
              <Card key={t.name + t.body}>
                <div className="flex gap-1 text-gold" aria-label={`${t.rating} out of 5 stars`}>
                  {Array.from({ length: t.rating }).map((_, i) => <Star key={i} className="size-4 fill-current" aria-hidden />)}
                </div>
                <p className="mt-3">{t.body}</p>
                <p className="mt-4 text-sm font-semibold text-plum">{t.name}</p>
              </Card>
            ))}
          </div>
        </Section>
      )}

      <Section eyebrow="Simple" title="How it works">
        <ol className="grid gap-6 md:grid-cols-4">
          {howItWorks.map((s, i) => (
            <li key={s.title}>
              <Reveal delay={i * 0.08}>
                <span className="font-serif text-4xl text-gold">{String(i + 1).padStart(2, "0")}</span>
                <h3 className="mt-1 text-xl text-plum">{s.title}</h3>
                <p className="mt-1 text-sm text-ink-muted">{s.text}</p>
              </Reveal>
            </li>
          ))}
        </ol>
      </Section>

      {faqs.length > 0 && (
        <>
          <JsonLd data={faqLd(faqs.slice(0, 4))} />
          <Section tone="blush" title="Questions, answered">
            <div className="mx-auto max-w-3xl space-y-3">
              {faqs.slice(0, 4).map((f) => (
                <details key={f.q} className="rounded-2xl bg-white p-5">
                  <summary className="cursor-pointer font-semibold text-plum">{f.q}</summary>
                  <p className="mt-3 text-ink-muted">{f.a}</p>
                </details>
              ))}
            </div>
          </Section>
        </>
      )}

      <section className="bg-plum text-ivory">
        <div className="mx-auto max-w-4xl px-4 py-16 text-center">
          <h2 className="text-3xl md:text-5xl">Dates fill fast this wedding season</h2>
          <p className="mt-3 text-ivory/80">Reserve your date and book a bridal trial today.</p>
          <div className="mt-8 flex flex-wrap justify-center gap-4">
            <Button href="/book" variant="gold">Book Now</Button>
            {wa && <Button href={wa} variant="outline" external><span className="text-ivory">WhatsApp us</span></Button>}
          </div>
        </div>
      </section>
    </>
  );
}

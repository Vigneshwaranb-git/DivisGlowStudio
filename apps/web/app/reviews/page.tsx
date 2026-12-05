import type { Metadata } from "next";
import { Star } from "lucide-react";
import { Card, PageHero, Section } from "@/components/ui";
import { getSettings, getTestimonials } from "@/lib/api";
import { socialLinks } from "@/lib/settings";

export const revalidate = 300;

export const metadata: Metadata = {
  title: "Client Reviews",
  description: "What brides and students say about Divi's Glow Studio in Salem.",
  alternates: { canonical: "/reviews" },
};

export default async function ReviewsPage() {
  const [testimonials, settings] = await Promise.all([getTestimonials(), getSettings()]);
  const google = socialLinks(settings).find((l) => l.label === "Google reviews");
  return (
    <>
      <PageHero eyebrow="Reviews" title="Kind words" />
      <Section>
        {testimonials.length === 0 ? (
          <p className="text-center text-body-muted">Client reviews will appear here soon.</p>
        ) : (
          <div className="grid gap-6 md:grid-cols-3">
            {testimonials.map((t) => (
              <Card key={t.id}>
                <div className="flex gap-1 text-gold" role="img" aria-label={`${t.rating} out of 5 stars`}>
                  {Array.from({ length: t.rating }).map((_, i) => <Star key={i} className="size-4 fill-current" aria-hidden />)}
                </div>
                <p className="mt-3">{t.body}</p>
                <p className="mt-4 text-sm font-semibold text-heading">{t.customer_name}</p>
              </Card>
            ))}
          </div>
        )}
        {google && (
          <p className="mt-10 text-center">
            <a className="font-semibold text-heading underline underline-offset-2" href={google.url} target="_blank" rel="noopener noreferrer">
              Read more reviews on Google
            </a>
          </p>
        )}
      </Section>
    </>
  );
}

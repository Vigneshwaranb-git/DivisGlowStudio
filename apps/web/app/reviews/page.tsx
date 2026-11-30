import type { Metadata } from "next";
import { Star } from "lucide-react";
import { Card, PageHero, Section } from "@/components/ui";
import { testimonials } from "@/lib/content";

export const metadata: Metadata = {
  title: "Client Reviews",
  description: "What brides and students say about Divi's Glow Studio in Salem.",
  alternates: { canonical: "/reviews" },
};

export default function ReviewsPage() {
  return (
    <>
      <PageHero eyebrow="Reviews" title="Kind words" />
      <Section>
        {testimonials.length === 0 ? (
          <p className="text-center text-ink-muted">Client reviews will appear here soon.</p>
        ) : (
          <div className="grid gap-6 md:grid-cols-3">
            {testimonials.map((t) => (
              <Card key={t.name + t.body}>
                <div className="flex gap-1 text-gold" aria-label={`${t.rating} out of 5 stars`}>
                  {Array.from({ length: t.rating }).map((_, i) => <Star key={i} className="size-4 fill-current" aria-hidden />)}
                </div>
                <p className="mt-3">{t.body}</p>
                <p className="mt-4 text-sm font-semibold text-plum">{t.name}</p>
              </Card>
            ))}
          </div>
        )}
      </Section>
    </>
  );
}

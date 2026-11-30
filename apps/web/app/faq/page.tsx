import type { Metadata } from "next";
import { PageHero, Section } from "@/components/ui";
import { JsonLd, faqLd } from "@/components/json-ld";
import { faqs } from "@/lib/content";

export const metadata: Metadata = {
  title: "FAQs",
  description: "Answers about bridal makeup, classes, payments and travel at Divi's Glow Studio.",
  alternates: { canonical: "/faq" },
};

export default function FaqPage() {
  const groups = [...new Set(faqs.map((f) => f.group))];
  return (
    <>
      {faqs.length > 0 && <JsonLd data={faqLd(faqs)} />}
      <PageHero eyebrow="FAQ" title="Questions, answered" />
      <Section>
        {faqs.length === 0 ? (
          <p className="text-center text-ink-muted">FAQs coming soon.</p>
        ) : (
          <div className="mx-auto max-w-3xl space-y-10">
            {groups.map((g) => (
              <div key={g}>
                <h2 className="mb-4 text-2xl text-plum">{g}</h2>
                <div className="space-y-3">
                  {faqs.filter((f) => f.group === g).map((f) => (
                    <details key={f.q} className="rounded-2xl bg-white p-5">
                      <summary className="cursor-pointer font-semibold text-plum">{f.q}</summary>
                      <p className="mt-3 text-ink-muted">{f.a}</p>
                    </details>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </Section>
    </>
  );
}

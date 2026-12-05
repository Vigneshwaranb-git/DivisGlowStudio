import type { Metadata } from "next";
import { PageHero, Section } from "@/components/ui";
import { JsonLd, faqLd } from "@/components/json-ld";
import { getFaqs } from "@/lib/api";

export const revalidate = 300;

export const metadata: Metadata = {
  title: "FAQs",
  description: "Answers about bridal makeup, classes, payments and travel at Divi's Glow Studio.",
  alternates: { canonical: "/faq" },
};

export default async function FaqPage() {
  const faqs = await getFaqs();
  const groups = [...new Set(faqs.map((f) => f.group))];
  return (
    <>
      {faqs.length > 0 && <JsonLd data={faqLd(faqs.map((f) => ({ q: f.question, a: f.answer_md })))} />}
      <PageHero eyebrow="FAQ" title="Questions, answered" />
      <Section>
        {faqs.length === 0 ? (
          <p className="text-center text-body-muted">FAQs coming soon.</p>
        ) : (
          <div className="mx-auto max-w-3xl space-y-10">
            {groups.map((g) => (
              <div key={g}>
                <h2 className="mb-4 text-2xl text-heading">{g}</h2>
                <div className="space-y-3">
                  {faqs.filter((f) => f.group === g).map((f) => (
                    <details key={f.id} className="rounded-2xl bg-surface p-5">
                      <summary className="cursor-pointer font-semibold text-heading">{f.question}</summary>
                      <p className="mt-3 text-body-muted">{f.answer_md}</p>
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

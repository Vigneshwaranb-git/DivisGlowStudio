import { JsonLd, faqLd } from "@/components/json-ld";
import { TamilPage, tamilMeta } from "@/components/tamil";
import { PageHero, Section } from "@/components/ui";
import { getFaqs, getTamil } from "@/lib/api";
import { pick, ta } from "@/lib/i18n";

export const revalidate = 300;
export const metadata = tamilMeta("/ta/faq", ta("faq.title"), ta("faq.title"));

export default async function TamilFaq() {
  const [faqs, tr] = await Promise.all([getFaqs(), getTamil()]);
  const groups = [...new Set(faqs.map((f) => f.group))];
  const q = (f: (typeof faqs)[number]) => pick(tr, "faq", f.id, "question", f.question);
  const a = (f: (typeof faqs)[number]) => pick(tr, "faq", f.id, "answer_md", f.answer_md);
  return (
    <TamilPage>
      {faqs.length > 0 && <JsonLd data={{ ...faqLd(faqs.map((f) => ({ q: q(f), a: a(f) }))), inLanguage: "ta-IN" }} />}
      <PageHero eyebrow={ta("faq.eyebrow")} title={ta("faq.title")} />
      <Section>
        {faqs.length === 0 ? (
          <p className="text-center text-body-muted">{ta("faq.empty")}</p>
        ) : (
          <div className="mx-auto max-w-3xl space-y-10">
            {groups.map((g) => (
              <div key={g}>
                <h2 className="mb-4 text-2xl text-heading">{g}</h2>
                <div className="space-y-3">
                  {faqs.filter((f) => f.group === g).map((f) => (
                    <details key={f.id} className="rounded-2xl bg-surface p-5">
                      <summary className="cursor-pointer font-semibold text-heading">{q(f)}</summary>
                      <p className="mt-3 text-body-muted">{a(f)}</p>
                    </details>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </Section>
    </TamilPage>
  );
}

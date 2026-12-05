import type { Metadata } from "next";
import { Button, Card, PageHero, Section } from "@/components/ui";
import { MediaImage } from "@/components/media-image";
import { getClasses } from "@/lib/api";
import { formatDate, priceFrom } from "@/lib/format";
import { classCover } from "@/lib/slots";

export const revalidate = 300;

export const metadata: Metadata = {
  title: "Saree Pleating & Draping Classes in Salem",
  description: "One-day saree pleating and draping classes in Salem. See upcoming batches and enrol online.",
  alternates: { canonical: "/classes" },
};

export default async function ClassesPage() {
  const classes = await getClasses();
  return (
    <>
      <PageHero eyebrow="Classes" title="Learn saree artistry" intro="Saree pleating and draping classes in Salem." />
      <Section>
        {classes.length === 0 ? (
          <p className="text-center text-body-muted">New classes will be announced soon.</p>
        ) : (
          <div className="grid gap-6 md:grid-cols-2">
            {classes.map((c) => {
              const next = c.batches[0];
              return (
                <Card key={c.id} className="overflow-hidden p-0">
                  <MediaImage media={classCover(c)} fill sizes="(min-width: 768px) 50vw, 100vw" wrapperClassName="aspect-[16/9]" />
                  <div className="p-6">
                    <h2 className="text-2xl text-heading">{c.name}</h2>
                    {c.summary && <p className="mt-2 text-body-muted">{c.summary}</p>}
                    {c.duration_text && <p className="mt-3 text-sm">Duration: {c.duration_text}</p>}
                    <p className="text-sm font-semibold">{priceFrom(c.fee_paise, "Fee")}</p>
                    <p className="mt-3 text-sm text-body-muted">
                      {next
                        ? `Next batch: ${formatDate(next.starts_at)} (${next.seats_left > 0 ? `${next.seats_left} seats left` : "full"})`
                        : "Next batch dates coming soon."}
                    </p>
                    <div className="mt-5"><Button href={`/classes/${c.slug}`}>View details</Button></div>
                  </div>
                </Card>
              );
            })}
          </div>
        )}
      </Section>
    </>
  );
}

import type { Metadata } from "next";
import { PageHero, Section, Card, Button } from "@/components/ui";
import { classes, formatPrice } from "@/lib/content";

export const metadata: Metadata = {
  title: "Saree Pleating & Draping Classes in Salem",
  description: "One-day saree pleating and draping classes in Salem. See upcoming batches and enrol online.",
  alternates: { canonical: "/classes" },
};

export default function ClassesPage() {
  return (
    <>
      <PageHero eyebrow="Classes" title="Learn saree artistry" intro="Saree pleating and draping classes in Salem." />
      <Section>
        <div className="grid gap-6 md:grid-cols-2">
          {classes.map((c) => (
            <Card key={c.slug}>
              <h2 className="text-2xl text-plum">{c.name}</h2>
              <p className="mt-2 text-ink-muted">{c.summary}</p>
              {c.duration && <p className="mt-3 text-sm">Duration: {c.duration}</p>}
              {formatPrice(c.feePaise, "Fee") && <p className="text-sm font-semibold">{formatPrice(c.feePaise, "Fee")}</p>}
              <p className="mt-3 text-sm text-ink-muted">
                {c.batches.length ? `${c.batches.length} upcoming batch(es)` : "Next batch dates coming soon."}
              </p>
              <div className="mt-5"><Button href={`/classes/${c.slug}`}>View details</Button></div>
            </Card>
          ))}
        </div>
      </Section>
    </>
  );
}

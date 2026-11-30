import type { Metadata } from "next";
import { Button, PageHero, Section } from "@/components/ui";

export const metadata: Metadata = {
  title: "Bridal Makeup Gallery",
  description: "Portfolio of bridal, reception, party and saree draping looks by Divi's Glow Studio, Salem.",
  alternates: { canonical: "/gallery" },
};

export default function GalleryPage() {
  return (
    <>
      <PageHero eyebrow="Portfolio" title="Our work" intro="A look at our work." />
      <Section>
        <div className="mx-auto max-w-xl space-y-5 text-center">
          <p className="text-ink-muted">
            Our portfolio is being curated with client permission. Get in touch to see more of our work.
          </p>
          <Button href="/contact">Get in touch</Button>
        </div>
      </Section>
    </>
  );
}

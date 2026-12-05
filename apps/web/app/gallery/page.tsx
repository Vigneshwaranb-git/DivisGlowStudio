import type { Metadata } from "next";
import { GalleryGrid } from "@/components/gallery/gallery-grid";
import { Button, PageHero, Section } from "@/components/ui";
import { getGallery } from "@/lib/api";
import { galleryItemsOrSamples } from "@/lib/slots";

export const revalidate = 300;

export const metadata: Metadata = {
  title: "Bridal Makeup Gallery",
  description: "Portfolio of bridal, reception, party and saree draping looks by Divi's Glow Studio, Salem.",
  alternates: { canonical: "/gallery" },
};

export default async function GalleryPage() {
  const { items } = await getGallery({ pageSize: 100 });
  const grid = galleryItemsOrSamples(items);
  return (
    <>
      <PageHero eyebrow="Portfolio" title="Our work" intro="A look at our work." />
      <Section>
        {grid.length === 0 ? (
          <div className="mx-auto max-w-xl space-y-5 text-center">
            <p className="text-body-muted">
              Our portfolio is being curated with client permission. Get in touch to see more of our work.
            </p>
            <Button href="/contact">Get in touch</Button>
          </div>
        ) : (
          <GalleryGrid items={grid} />
        )}
      </Section>
    </>
  );
}

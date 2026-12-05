import type { Metadata } from "next";
import { MediaImage } from "@/components/media-image";
import { PageHero, Section } from "@/components/ui";
import { aboutImage } from "@/lib/slots";

export const metadata: Metadata = {
  title: "About the Artist",
  description: "Meet the makeup artist behind Divi's Glow Studio in Salem.",
  alternates: { canonical: "/about" },
};

export default function AboutPage() {
  return (
    <>
      <PageHero eyebrow="About" title="The artist behind the glow" />
      <Section>
        <div className="mx-auto grid max-w-5xl items-center gap-10 md:grid-cols-2">
          <MediaImage media={aboutImage()} fill priority sizes="(min-width: 768px) 50vw, 100vw" wrapperClassName="aspect-[4/3] rounded-3xl" />
          <div className="space-y-4">
            <p className="text-lg">
              Divi&apos;s Glow Studio is a makeup and saree artistry studio in Salem, Tamil Nadu, creating bridal, party and
              occasion looks, and teaching saree pleating and draping.
            </p>
            <p className="text-body-muted">The artist&apos;s story, training and studio photos will be added here.</p>
          </div>
        </div>
      </Section>
    </>
  );
}

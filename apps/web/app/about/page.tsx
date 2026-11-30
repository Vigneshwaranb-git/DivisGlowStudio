import type { Metadata } from "next";
import { PageHero, Prose } from "@/components/ui";

export const metadata: Metadata = {
  title: "About the Artist",
  description: "Meet the makeup artist behind Divi's Glow Studio in Salem.",
  alternates: { canonical: "/about" },
};

export default function AboutPage() {
  return (
    <>
      <PageHero eyebrow="About" title="The artist behind the glow" />
      <Prose>
        <p>
          Divi&apos;s Glow Studio is a makeup and saree artistry studio in Salem, Tamil Nadu, creating
          bridal, party and occasion looks, and teaching saree pleating and draping.
        </p>
        <p className="text-ink-muted">The artist&apos;s story, training and studio photos will be added here.</p>
      </Prose>
    </>
  );
}

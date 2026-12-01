import type { Metadata } from "next";
import { Button, PageHero, Section } from "@/components/ui";
import { getSettingsSafe } from "@/lib/api";
import { whatsappHref } from "@/lib/settings";

export const revalidate = 300;

export const metadata: Metadata = {
  title: "Book Your Date",
  description: "Book bridal makeup, party makeup or a saree class at Divi's Glow Studio.",
  robots: { index: false },
};

export default async function BookPage() {
  const wa = whatsappHref(await getSettingsSafe(), "Hi! I'd like to book. My event date is: ");
  return (
    <>
      <PageHero eyebrow="Booking" title="Reserve your date" intro="Online booking and payment opens soon." />
      <Section>
        <div className="mx-auto max-w-xl space-y-5 text-center">
          <p className="text-ink-muted">Until then, message us with your event date and we&apos;ll confirm availability.</p>
          {wa ? <Button href={wa} external>Message on WhatsApp</Button> : <Button href="/contact">Contact us</Button>}
        </div>
      </Section>
    </>
  );
}

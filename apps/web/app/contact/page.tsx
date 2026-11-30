import type { Metadata } from "next";
import { Button, PageHero, Section } from "@/components/ui";
import { whatsappLink } from "@/lib/site";

export const metadata: Metadata = {
  title: "Contact & Enquiries",
  description: "Contact Divi's Glow Studio in Salem for bridal makeup, party makeup and saree classes.",
  alternates: { canonical: "/contact" },
};

export default function ContactPage() {
  const wa = whatsappLink("Hi! I have an enquiry about your services.");
  const tel = process.env.NEXT_PUBLIC_PHONE_NUMBER;
  return (
    <>
      <PageHero eyebrow="Contact" title="Let's plan your look" />
      <Section>
        <div className="mx-auto max-w-xl space-y-6 text-center">
          <p className="text-ink-muted">Reach out and we&apos;ll get back to you.</p>
          <div className="flex flex-wrap justify-center gap-4">
            {wa && <Button href={wa} external>WhatsApp</Button>}
            {tel && <Button href={`tel:${tel}`} variant="outline" external>Call</Button>}
            <Button href="/book" variant="gold">Book online</Button>
          </div>
          {!wa && !tel && <p className="text-sm text-ink-muted">Contact details coming soon.</p>}
        </div>
      </Section>
    </>
  );
}

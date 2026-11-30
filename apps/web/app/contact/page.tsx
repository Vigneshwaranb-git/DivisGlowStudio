import type { Metadata } from "next";
import { Button, PageHero, Section } from "@/components/ui";
import { EnquiryForm } from "@/components/enquiry-form";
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
        <div className="mx-auto grid max-w-5xl gap-10 md:grid-cols-[1fr_1.4fr]">
          <div className="space-y-5">
            <p className="text-ink-muted">Send an enquiry and we&apos;ll get back to you, or reach us directly.</p>
            <div className="flex flex-wrap gap-3">
              {wa && <Button href={wa} external>WhatsApp</Button>}
              {tel && <Button href={`tel:${tel}`} variant="outline" external>Call</Button>}
              <Button href="/book" variant="gold">Book online</Button>
            </div>
            {!wa && !tel && <p className="text-sm text-ink-muted">Phone and WhatsApp details coming soon.</p>}
          </div>
          <EnquiryForm />
        </div>
      </Section>
    </>
  );
}

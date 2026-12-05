import type { Metadata } from "next";
import { Instagram } from "lucide-react";
import { Button, PageHero, Section } from "@/components/ui";
import { EnquiryForm } from "@/components/enquiry-form";
import { getSettingsSafe } from "@/lib/api";
import { formatAddress, instagramHandle, instagramUrl, phoneNumber, whatsappHref } from "@/lib/settings";

export const revalidate = 300;

export const metadata: Metadata = {
  title: "Contact & Enquiries",
  description: "Contact Divi's Glow Studio in Salem for bridal makeup, party makeup and saree classes.",
  alternates: { canonical: "/contact" },
};

export default async function ContactPage() {
  const settings = await getSettingsSafe();
  const wa = whatsappHref(settings, "Hi! I have an enquiry about your services.");
  const tel = phoneNumber(settings);
  const address = formatAddress(settings.business?.address);
  const mapUrl = settings.business?.map_url;
  return (
    <>
      <PageHero eyebrow="Contact" title="Let's plan your look" />
      <Section>
        <div className="mx-auto grid max-w-5xl gap-10 md:grid-cols-[1fr_1.4fr]">
          <div className="space-y-5">
            <p className="text-body-muted">Send an enquiry and we&apos;ll get back to you, or reach us directly.</p>
            <div className="flex flex-wrap gap-3">
              {wa && <Button href={wa} external>WhatsApp</Button>}
              {tel && <Button href={`tel:${tel}`} variant="outline" external>Call</Button>}
              <Button href="/book" variant="gold">Book online</Button>
            </div>
            <a
              href={instagramUrl(settings)}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex min-h-11 items-center gap-2 font-semibold text-heading hover:text-gold-light"
            >
              <Instagram className="size-5 text-gold" aria-hidden /> Message us on Instagram: @{instagramHandle(settings)}
            </a>
            {address && <p className="text-sm">{address}</p>}
            {mapUrl && (
              <a className="text-sm font-semibold text-heading underline underline-offset-2" href={mapUrl} target="_blank" rel="noopener noreferrer">
                Open in Google Maps
              </a>
            )}
            {!wa && !tel && !address && <p className="text-sm text-body-muted">Phone, WhatsApp and address details coming soon.</p>}
          </div>
          <EnquiryForm />
        </div>
      </Section>
    </>
  );
}

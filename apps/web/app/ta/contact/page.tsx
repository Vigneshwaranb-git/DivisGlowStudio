import { Instagram } from "lucide-react";
import { TamilPage, tamilMeta } from "@/components/tamil";
import { Button, PageHero, Section } from "@/components/ui";
import { getSettings } from "@/lib/api";
import { ta } from "@/lib/i18n";
import { formatAddress, instagramHandle, instagramUrl, phoneNumber, whatsappHref } from "@/lib/settings";

export const revalidate = 300;
export const metadata = tamilMeta("/ta/contact", ta("contact.title"), ta("contact.text"));

export default async function TamilContact() {
  const settings = await getSettings();
  const wa = whatsappHref(settings, ta("contact.wa_message"));
  const tel = phoneNumber(settings);
  const address = formatAddress(settings.business?.address);
  const mapUrl = settings.business?.map_url;
  return (
    <TamilPage>
      <PageHero eyebrow={ta("contact.eyebrow")} title={ta("contact.title")} />
      <Section>
        <div className="mx-auto max-w-2xl space-y-5">
          <p className="text-body-muted">{ta("contact.text")}</p>
          <div className="flex flex-wrap gap-3">
            {wa && <Button href={wa} external>{ta("btn.whatsapp")}</Button>}
            {tel && <Button href={`tel:${tel}`} variant="outline" external>{ta("btn.call")}</Button>}
            <Button href="/book" variant="gold">{ta("contact.book_online")}</Button>
          </div>
          <a href={instagramUrl(settings)} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-11 items-center gap-2 font-semibold text-heading hover:text-link-hover">
            <Instagram className="size-5 text-gold" aria-hidden /> {ta("contact.instagram")}: @{instagramHandle(settings)}
          </a>
          {address && <p className="text-sm">{address}</p>}
          {mapUrl && (
            <a className="text-sm font-semibold text-heading underline underline-offset-2" href={mapUrl} target="_blank" rel="noopener noreferrer">{ta("contact.map")}</a>
          )}
          <p className="text-sm text-body-muted">
            {ta("contact.form_note")} <a href="/contact" lang="en" className="font-semibold text-heading underline">{ta("contact.form_link")}</a>
          </p>
        </div>
      </Section>
    </TamilPage>
  );
}

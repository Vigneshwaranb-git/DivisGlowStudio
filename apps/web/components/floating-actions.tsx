import Link from "next/link";
import { ContactDock } from "./contact-dock";
import { instagramUrl, phoneNumber, whatsappHref } from "@/lib/settings";
import type { SiteSettings } from "@/lib/types";

const base = "flex min-h-11 flex-1 items-center justify-center text-sm font-semibold";

/** Mobile bottom bar: Call, WhatsApp, Instagram, Book. Call/WhatsApp appear once numbers are set. */
export function FloatingActions({ settings }: { settings: SiteSettings }) {
  const wa = whatsappHref(settings, "Hi! I'd like to know more about your services.");
  const tel = phoneNumber(settings);
  return (
    <>
    <ContactDock whatsapp={wa} tel={tel} />
    <div className="fixed inset-x-0 bottom-0 z-50 flex divide-x divide-gold/30 bg-plum text-ivory md:hidden">
      {tel && (
        <a href={`tel:${tel}`} className={base}>
          Call
        </a>
      )}
      {wa && (
        <a href={wa} className={base} target="_blank" rel="noopener noreferrer">
          WhatsApp
        </a>
      )}
      <a href={instagramUrl(settings)} className={base} target="_blank" rel="noopener noreferrer">
        Instagram
      </a>
      <Link href="/book" className={`${base} bg-gold text-plum-dark`}>
        Book
      </Link>
    </div>
    </>
  );
}

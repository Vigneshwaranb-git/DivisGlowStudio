import { Instagram, Mail, Phone } from "lucide-react";
import { instagramHandle, instagramUrl, phoneNumber } from "@/lib/settings";
import type { SiteSettings } from "@/lib/types";

/** Slim contact strip above the header (desktop). Phone and email only appear once the studio has entered them. */
export function TopBar({ settings }: { settings: SiteSettings }) {
  const tel = phoneNumber(settings);
  const email = settings.business?.email;
  const link = "inline-flex min-h-8 items-center gap-1.5 hover:text-gold-light";
  return (
    <div className="hidden bg-plum-dark text-xs text-ivory/90 md:block">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-1">
        <p>Bridal makeup &amp; saree artistry · Salem, Tamil Nadu</p>
        <div className="flex items-center gap-5">
          {tel && (
            <a href={`tel:${tel}`} className={link}>
              <Phone className="size-3.5" aria-hidden /> {tel}
            </a>
          )}
          {email && (
            <a href={`mailto:${email}`} className={link}>
              <Mail className="size-3.5" aria-hidden /> {email}
            </a>
          )}
          <a href={instagramUrl(settings)} target="_blank" rel="noopener noreferrer" className={link}>
            <Instagram className="size-3.5" aria-hidden /> @{instagramHandle(settings)}
            <span className="sr-only"> (opens in a new tab)</span>
          </a>
        </div>
      </div>
    </div>
  );
}

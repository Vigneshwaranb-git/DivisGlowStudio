import { CookieSettingsButton } from "./cookie-settings-button";
import Image from "next/image";
import Link from "next/link";
import { Instagram } from "lucide-react";
import logoLight from "@/public/brand/logo-light.png";
import { site } from "@/lib/site";
import { formatAddress, instagramHandle, instagramUrl, phoneNumber, socialLinks } from "@/lib/settings";
import { locationPath } from "@/lib/locations";
import type { LocationSummary, SiteSettings } from "@/lib/types";

const policies = [
  { href: "/policies/cancellation", label: "Cancellation & Refunds" },
  { href: "/policies/privacy", label: "Privacy" },
  { href: "/policies/terms", label: "Terms" },
  { href: "/blog", label: "Blog" },
];

export function Footer({ settings, areas = [] }: { settings: SiteSettings; areas?: LocationSummary[] }) {
  const address = formatAddress(settings.business?.address);
  const phone = phoneNumber(settings);
  const hours = settings.hours ?? [];
  const links = socialLinks(settings);
  return (
    <footer className="theme-dark bg-plum text-ivory">
      <div className="mx-auto grid max-w-6xl gap-8 px-4 py-12 md:grid-cols-4">
        <div>
          <Image src={logoLight} alt={site.name} sizes="192px" className="h-auto w-48" />
          <p className="mt-2 text-sm text-gold-light">{site.tagline}</p>
          <p className="mt-4 text-sm">{address || site.city}</p>
          {phone && (
            <p className="mt-1 text-sm">
              <a href={`tel:${phone}`} className="underline underline-offset-2">
                {phone}
              </a>
            </p>
          )}
          <a
            href={instagramUrl(settings)}
            target="_blank"
            rel="noopener noreferrer"
            className="mt-4 inline-flex min-h-11 items-center gap-2 text-sm font-semibold text-gold-light hover:text-ivory"
          >
            <Instagram className="size-4" aria-hidden /> @{instagramHandle(settings)}
          </a>
        </div>
        {hours.length > 0 && (
          <div className="text-sm">
            <p className="mb-3 font-semibold text-gold-light">Hours</p>
            <ul className="space-y-1">
              {hours.map((h) => (
                <li key={h.days}>
                  {h.days}: {h.opens} to {h.closes}
                </li>
              ))}
            </ul>
          </div>
        )}
        <nav aria-label="Footer" className="text-sm">
          <p className="mb-3 font-semibold text-gold-light">Explore</p>
          <ul className="space-y-2">
            <li><Link href="/faq">FAQ</Link></li>
            <li><Link href="/contact">Contact</Link></li>
            <li><Link href="/book">Book</Link></li>
            {links.map((l) => (
              <li key={l.url}>
                <a href={l.url} target="_blank" rel="noopener noreferrer">
                  {l.label}
                </a>
              </li>
            ))}
          </ul>
        </nav>
        <nav aria-label="Policies" className="text-sm">
          <p className="mb-3 font-semibold text-gold-light">Policies</p>
          <ul className="space-y-2">
            {policies.map((p) => (
              <li key={p.href}><Link href={p.href}>{p.label}</Link></li>
            ))}
            <CookieSettingsButton />
          </ul>
        </nav>
      </div>
      {areas.length > 0 && (
        <div className="mx-auto max-w-6xl px-4 pb-8">
          <nav aria-label="Areas we serve" className="text-sm">
            <p className="mb-3 font-semibold text-gold-light">Areas we serve</p>
            <ul className="flex flex-wrap gap-x-5 gap-y-2">
              {areas.map((a) => (
                <li key={a.slug}>
                  <Link href={locationPath(a.slug)}>Bridal makeup in {a.town}</Link>
                </li>
              ))}
            </ul>
          </nav>
        </div>
      )}
      <div className="border-t border-gold/30 py-4 text-center text-xs text-gold-light">
        © {new Date().getFullYear()} {site.name}. All rights reserved.
      </div>
    </footer>
  );
}

"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { nav } from "@/lib/site";
import { otherLanguagePath, ta, type CopyKey } from "@/lib/i18n";

const TAMIL_LABEL: Record<string, CopyKey> = {
  "/bridal": "nav.bridal",
  "/services": "nav.services",
  "/classes": "nav.classes",
  "/gallery": "nav.gallery",
  "/reviews": "nav.reviews",
  "/about": "nav.about",
  "/contact": "nav.contact",
};
// pages that exist in Tamil; the others link to the English page
const TAMIL_PAGES = new Set(["/bridal", "/services", "/classes", "/contact"]);

/** Main navigation. On /ta pages the labels are Tamil and links stay in Tamil where a Tamil page exists. A language switch sits at the end. */
export function HeaderNav() {
  const path = usePathname() ?? "/";
  const isTa = path === "/ta" || path.startsWith("/ta/");
  const other = otherLanguagePath(path);
  return (
    <>
      <nav aria-label="Main" className="hidden items-center gap-7 text-xs font-medium uppercase tracking-[0.18em] md:flex">
        {nav.map((n) => (
          <Link
            key={n.href}
            href={isTa && TAMIL_PAGES.has(n.href) ? `/ta${n.href}` : n.href}
            lang={isTa && TAMIL_LABEL[n.href] ? "ta" : undefined}
            className="nav-link text-body hover:text-heading"
          >
            {isTa && TAMIL_LABEL[n.href] ? ta(TAMIL_LABEL[n.href]) : n.label}
          </Link>
        ))}
      </nav>
      <Link
        href="/book"
        lang={isTa ? "ta" : undefined}
        className="inline-flex min-h-11 items-center rounded-full border border-gold/70 bg-gold/15 px-5 text-xs font-semibold uppercase tracking-widest text-gold-light transition hover:bg-gold hover:text-plum-dark"
      >
        {isTa ? ta("nav.check_date") : "Check date"}
      </Link>
      {other && (
        <Link href={other} hrefLang={isTa ? "en" : "ta"} lang={isTa ? "en" : "ta"} className="inline-flex min-h-11 items-center px-2 text-sm font-semibold text-heading underline-offset-2 hover:underline">
          {isTa ? "English" : "தமிழ்"}
        </Link>
      )}
    </>
  );
}

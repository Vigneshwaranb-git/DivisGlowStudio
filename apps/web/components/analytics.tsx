"use client";

import { usePathname } from "next/navigation";
import { useEffect, useRef } from "react";
import { analyticsConfigured, disableVendors, loadVendors, pageView, track } from "@/lib/analytics";
import { captureAttribution } from "@/lib/attribution";
import { getConsent, onConsentChange } from "@/lib/consent";

/**
 * Mounted once in the layout. Loads GA4 / Meta Pixel ONLY after the visitor accepts cookies, records where the
 * visitor came from (UTM / referrer) and reports clicks on call and WhatsApp links.
 */
export function Analytics() {
  const pathname = usePathname();
  const first = useRef(true);

  // attribution works without cookies (sessionStorage), so it runs regardless of consent
  useEffect(() => {
    captureAttribution();
  }, [pathname]);

  useEffect(() => {
    if (!analyticsConfigured) return;
    if (getConsent() === "granted") loadVendors();
    return onConsentChange((c) => (c === "granted" ? loadVendors() : disableVendors()));
  }, []);

  // GA4 records history changes itself; the Meta Pixel needs a PageView per client-side navigation
  useEffect(() => {
    if (first.current) {
      first.current = false;
      return;
    }
    pageView();
  }, [pathname]);

  // one delegated listener instead of wiring every call / WhatsApp button
  useEffect(() => {
    if (!analyticsConfigured) return;
    const onClick = (e: MouseEvent) => {
      const a = (e.target as Element | null)?.closest?.("a[href]") as HTMLAnchorElement | null;
      if (!a) return;
      const href = a.getAttribute("href") ?? "";
      const where = a.closest("header") ? "header" : a.closest("footer") ? "footer" : a.closest("main") ? "page" : "chrome";
      if (href.startsWith("tel:")) track("click_call", { location: where });
      else if (/^https:\/\/(wa\.me|api\.whatsapp\.com)\//.test(href)) track("click_whatsapp", { location: where });
    };
    document.addEventListener("click", onClick, true);
    return () => document.removeEventListener("click", onClick, true);
  }, []);

  return null;
}

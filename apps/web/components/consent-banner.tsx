"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { analyticsConfigured } from "@/lib/analytics";
import { getConsent, OPEN_SETTINGS, setConsent } from "@/lib/consent";

/** Cookie choice. Accept and Reject are equally prominent; analytics stays off until Accept. Re-openable from the footer. */
export function ConsentBanner() {
  const [open, setOpen] = useState(false);
  const heading = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    if (!analyticsConfigured) return;
    setOpen(getConsent() === null);
    const reopen = () => {
      setOpen(true);
      setTimeout(() => heading.current?.focus(), 0);
    };
    window.addEventListener(OPEN_SETTINGS, reopen);
    return () => window.removeEventListener(OPEN_SETTINGS, reopen);
  }, []);

  if (!open) return null;
  const choose = (v: "granted" | "denied") => {
    setConsent(v);
    setOpen(false);
  };
  const btn = "min-h-11 flex-1 rounded-full px-5 text-sm font-semibold transition";
  return (
    <section
      aria-labelledby="consent-title"
      className="fixed inset-x-4 bottom-16 z-[55] rounded-2xl bg-surface p-5 shadow-2xl ring-1 ring-line md:bottom-6 md:left-6 md:right-auto md:max-w-sm"
    >
      <h2 id="consent-title" ref={heading} tabIndex={-1} className="text-xl text-heading outline-none">
        Your privacy
      </h2>
      <p className="mt-2 text-sm text-body">
        We use cookies to understand how the site is used and to measure our Instagram and Facebook ads. They stay off unless you
        accept. See our{" "}
        <Link href="/policies/privacy" className="underline">
          privacy policy
        </Link>
        .
      </p>
      <div className="mt-4 flex gap-3">
        <button type="button" onClick={() => choose("denied")} className={`${btn} border border-gold text-heading hover:bg-surface-hi`}>
          Reject
        </button>
        <button type="button" onClick={() => choose("granted")} className={`${btn} bg-gold text-plum-dark hover:bg-gold-light`}>
          Accept
        </button>
      </div>
    </section>
  );
}

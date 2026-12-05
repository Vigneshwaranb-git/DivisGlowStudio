"use client";

import { ArrowUp, MessageCircle, MessageSquareText, Phone } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

const item =
  "group relative flex size-12 items-center justify-center rounded-full bg-gold text-plum-dark shadow-lg shadow-black/30 transition duration-300 hover:-translate-y-0.5 hover:scale-105 hover:bg-gold-light";
const label =
  "pointer-events-none absolute right-14 whitespace-nowrap rounded-full bg-plum-dark px-3 py-1 text-xs font-semibold text-ivory opacity-0 shadow transition group-hover:opacity-100 group-focus-visible:opacity-100";

/** Desktop floating contact dock (mobile has the bottom bar). WhatsApp and Call appear only when the studio has set them. */
export function ContactDock({ whatsapp, tel }: { whatsapp: string | null; tel: string }) {
  const [top, setTop] = useState(false);
  useEffect(() => {
    const on = () => setTop(window.scrollY > 700);
    on();
    window.addEventListener("scroll", on, { passive: true });
    return () => window.removeEventListener("scroll", on);
  }, []);
  return (
    <div className="fixed bottom-6 right-6 z-40 hidden flex-col items-center gap-3 md:flex">
      {top && (
        <button type="button" aria-label="Back to top" onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })} className={item}>
          <ArrowUp className="size-5" aria-hidden />
          <span className={label} aria-hidden>
            Back to top
          </span>
        </button>
      )}
      <Link href="/contact" aria-label="Send an enquiry" className={item}>
        <MessageSquareText className="size-5" aria-hidden />
        <span className={label} aria-hidden>
          Send an enquiry
        </span>
      </Link>
      {tel && (
        <a href={`tel:${tel}`} aria-label="Call the studio" className={item}>
          <Phone className="size-5" aria-hidden />
          <span className={label} aria-hidden>
            Call us
          </span>
        </a>
      )}
      {whatsapp && (
        <a
          href={whatsapp}
          target="_blank"
          rel="noopener noreferrer"
          aria-label="Chat on WhatsApp (opens in a new tab)"
          className={`${item} pulse-ring bg-gold-light text-plum-dark`}
        >
          <MessageCircle className="size-6" aria-hidden />
          <span className={label} aria-hidden>
            Chat on WhatsApp
          </span>
        </a>
      )}
    </div>
  );
}

"use client";

import Image from "next/image";
import Link from "next/link";
import { ChevronDown } from "lucide-react";
import { HeroScene } from "./hero-scene";
import still from "@/public/hero/silk-still.webp";

const d = (s: string) => ({ "--d": s }) as React.CSSProperties;

type Props = {
  whatsapp?: string | null;
  headline: string;
  subheadline: string;
  /** Tamil (or other) wording for the fixed labels; English when omitted. */
  labels?: { place: string; book: string; join: string; chat: string; whatsapp: string };
  bookHref?: string;
  classesHref?: string;
};

const EN_LABELS = { place: "Salem, Tamil Nadu", book: "Book Bridal Trial", join: "Join a Class", chat: "Prefer to chat?", whatsapp: "WhatsApp us" };

/** "Bridal makeup & saree artistry in Salem" -> ["Bridal makeup & saree artistry", "in Salem"] (second line in italic gold). */
export function splitHeadline(text: string): [string, string | null] {
  const m = /^(.*\S)\s+(in\s+\S.*)$/i.exec(text.trim());
  return m ? [m[1], m[2]] : [text.trim(), null];
}

/**
 * Hero: a plum-silk background with the headline, text and buttons as real HTML on top. The still image
 * (`public/hero/silk-still.webp`, next/image with a blur placeholder) is always there and is the LCP element; on
 * capable desktop screens a live silk scene (hero-scene.tsx) fades in over it after load. Text contrast is held
 * by a plum overlay between the background and the text.
 */
export function Hero({ headline, subheadline, whatsapp, labels = EN_LABELS, bookHref = "/book", classesHref = "/classes" }: Props) {
  const [main, accent] = splitHeadline(headline);
  return (
    <section className="theme-dark relative isolate overflow-hidden bg-plum-dark text-ivory">
      <Image src={still} alt="" fill priority sizes="100vw" placeholder="blur" className="-z-20 object-cover" />
      <HeroScene />
      <div className="absolute inset-0 -z-[5] bg-gradient-to-r from-plum-dark/90 via-plum-dark/60 to-plum-dark/15" aria-hidden />
      <div className="absolute inset-x-0 bottom-0 -z-[5] h-1/3 bg-gradient-to-t from-plum-dark/70 to-transparent" aria-hidden />

      <div className="mx-auto flex min-h-[88svh] max-w-7xl flex-col justify-center px-6 py-24">
        <div className="max-w-4xl">
          <p style={d("0.03s")} className="hero-rise mb-5 inline-flex items-center gap-2 rounded-full border border-gold/35 bg-white/5 px-4 py-1.5 text-xs font-semibold uppercase tracking-[0.2em] text-gold-light">
            <span aria-hidden>✦</span> {labels.place}
          </p>
          <h1 style={d("0.1s")} className="hero-rise font-serif text-5xl font-normal leading-[1.06] tracking-tight text-ivory sm:text-6xl lg:text-7xl">
            {main}
            {accent && <span className="mt-1 block italic text-gold">{accent}</span>}
          </h1>
          <div className="rule-grow mt-6 h-px w-20 bg-gold" aria-hidden />
          <p style={d("0.2s")} className="hero-rise mt-6 max-w-lg text-base font-light leading-relaxed text-ivory/85 sm:text-lg">{subheadline}</p>
          <div style={d("0.3s")} className="hero-rise mt-10 flex flex-wrap items-center gap-4">
            <Link href={bookHref} className="btn-shine inline-flex min-h-11 items-center rounded-full bg-gold px-8 text-xs font-semibold uppercase tracking-[0.2em] text-plum-dark transition hover:bg-gold-light">
              {labels.book}
            </Link>
            <Link href={classesHref} className="inline-flex min-h-11 items-center rounded-full border border-ivory/40 px-8 text-xs uppercase tracking-[0.2em] text-ivory transition hover:border-gold hover:text-gold-light">
              {labels.join}
            </Link>
          </div>
          {whatsapp && (
            <p style={d("0.4s")} className="hero-rise mt-6 text-sm text-ivory/85">
              {labels.chat}{" "}
              <a href={whatsapp} target="_blank" rel="noopener noreferrer" className="font-semibold underline underline-offset-4 hover:text-gold-light">
                {labels.whatsapp}<span className="sr-only"> (opens in a new tab)</span>
              </a>
            </p>
          )}
        </div>
      </div>

      <button
        type="button"
        aria-label="Scroll down"
        onClick={() => window.scrollBy({ top: window.innerHeight * 0.85, behavior: "smooth" })}
        className="scroll-cue absolute bottom-5 left-1/2 hidden size-11 -translate-x-1/2 items-center justify-center rounded-full text-ivory/80 hover:text-ivory md:inline-flex"
      >
        <ChevronDown className="size-7" aria-hidden />
      </button>
    </section>
  );
}

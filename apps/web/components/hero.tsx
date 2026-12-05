"use client";

import Link from "next/link";
import { ChevronDown, Pause, Play } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { HeroScene } from "./hero-scene";
import { MediaImage, SampleBadge } from "./media-image";
import type { VideoView } from "@/lib/placeholders";

const d = (s: string) => ({ "--d": s }) as React.CSSProperties;

type Props = {
  video: VideoView | null;
  whatsapp?: string | null;
  headline: string;
  subheadline: string;
  /** Tamil (or other) wording for the fixed labels; English when omitted. */
  labels?: { place: string; book: string; join: string; chat: string; whatsapp: string };
  bookHref?: string;
  classesHref?: string;
};

const EN_LABELS = { place: "Salem, Tamil Nadu", book: "Book Bridal Trial", join: "Join a Class", chat: "Prefer to chat?", whatsapp: "WhatsApp us" };

/**
 * Full-bleed hero. The optimised poster image is the LCP element; the muted video fades in on
 * top once it is playing. Respects prefers-reduced-motion and has a pause control (WCAG 2.2.2).
 */
export function Hero({ video, headline, subheadline, whatsapp, labels = EN_LABELS, bookHref = "/book", classesHref = "/classes" }: Props) {
  const ref = useRef<HTMLVideoElement>(null);
  const [playing, setPlaying] = useState(false);

  const [src, setSrc] = useState<string | undefined>(undefined);

  // The poster is the LCP element, so the 2-3 MB video only starts once the page has loaded and the browser is
  // idle. Skipped for reduced motion and Save-Data, where the poster stays.
  useEffect(() => {
    if (!video) return;
    const conn = (navigator as Navigator & { connection?: { saveData?: boolean } }).connection;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches || conn?.saveData) return;
    const start = () => setSrc(video.src);
    const idle = () => (typeof window.requestIdleCallback === "function" ? window.requestIdleCallback(start, { timeout: 3000 }) : setTimeout(start, 1500));
    if (document.readyState === "complete") idle();
    else window.addEventListener("load", idle, { once: true });
    return () => window.removeEventListener("load", idle);
  }, [video]);

  useEffect(() => {
    if (src) ref.current?.play().catch(() => {}); // autoplay can be blocked (low-power mode); the poster stays visible
  }, [src]);

  function toggle() {
    const el = ref.current;
    if (!el) return;
    if (el.paused) void el.play();
    else el.pause();
  }

  const hasMedia = Boolean(video);
  return (
    <section className={`relative isolate overflow-hidden ${hasMedia ? "min-h-[88svh] bg-plum-dark text-ivory" : "bg-section"}`}>
      {video?.poster && (
        <MediaImage media={video.poster} fill priority sizes="100vw" className="kenburns object-[center_25%]" wrapperClassName="absolute inset-0 -z-20" />
      )}
      {video && (
        <video
          ref={ref}
          src={src}
          muted
          loop
          playsInline
          preload="none"
          aria-hidden
          onPlay={() => setPlaying(true)}
          onPause={() => setPlaying(false)}
          className={`absolute inset-0 -z-10 h-full w-full object-cover object-[center_25%] transition-opacity duration-700 ${playing ? "opacity-100" : "opacity-0"}`}
        />
      )}
      {hasMedia && <div className="absolute inset-0 -z-[5] bg-gradient-to-t from-plum-dark/85 via-plum-dark/45 to-plum-dark/25" aria-hidden />}
      <HeroScene />

      <div className={`mx-auto flex max-w-6xl flex-col items-center px-4 text-center ${hasMedia ? "min-h-[88svh] justify-end pb-20 pt-32" : "py-24 md:py-36"}`}>
        <p style={d("0.03s")} className={`hero-rise text-sm font-semibold uppercase tracking-widest ${hasMedia ? "text-gold-light" : "text-gold"}`}>
          {labels.place}
        </p>
        <h1 style={d("0.1s")} className={`hero-rise mx-auto mt-4 max-w-4xl text-4xl md:text-6xl ${hasMedia ? "text-ivory" : "text-heading"}`}>{headline}</h1>
        <div className="rule-grow mx-auto mt-6 h-px w-20 bg-gold" aria-hidden />
        <p style={d("0.2s")} className={`hero-rise mx-auto mt-6 max-w-xl text-lg ${hasMedia ? "text-ivory/90" : "text-body-muted"}`}>{subheadline}</p>
        <div style={d("0.3s")} className="hero-rise mt-10 flex flex-wrap justify-center gap-4">
          <Link href={bookHref} className="btn-shine inline-flex min-h-11 items-center rounded-full bg-gold px-8 text-sm font-semibold text-plum-dark transition hover:bg-gold-light">
            {labels.book}
          </Link>
          <Link
            href={classesHref}
            className={`inline-flex min-h-11 items-center rounded-full border px-8 text-sm font-semibold transition ${hasMedia ? "border-ivory text-ivory hover:bg-page/10" : "border-gold text-heading hover:bg-surface-hi"}`}
          >
            {labels.join}
          </Link>
        </div>
        {whatsapp && (
          <p style={d("0.4s")} className={`hero-rise mt-6 text-sm ${hasMedia ? "text-ivory/85" : "text-body-muted"}`}>
            {labels.chat}{" "}
            <a href={whatsapp} target="_blank" rel="noopener noreferrer" className="font-semibold underline underline-offset-4 hover:text-gold-light">
              {labels.whatsapp}<span className="sr-only"> (opens in a new tab)</span>
            </a>
          </p>
        )}
      </div>

      {hasMedia && (
        <button
          type="button"
          aria-label="Scroll down"
          onClick={() => window.scrollBy({ top: window.innerHeight * 0.85, behavior: "smooth" })}
          className="scroll-cue absolute bottom-5 left-1/2 hidden size-11 -translate-x-1/2 items-center justify-center rounded-full text-ivory/80 hover:text-ivory md:inline-flex"
        >
          <ChevronDown className="size-7" aria-hidden />
        </button>
      )}

      {video && (
        <button
          type="button"
          onClick={toggle}
          aria-label={playing ? "Pause background video" : "Play background video"}
          className="absolute bottom-4 right-4 inline-flex size-11 items-center justify-center rounded-full bg-plum-dark/70 text-ivory backdrop-blur hover:bg-plum-dark"
        >
          {playing ? <Pause className="size-5" aria-hidden /> : <Play className="size-5" aria-hidden />}
        </button>
      )}
      {video?.isPlaceholder && <SampleBadge text="Sample video" />}
    </section>
  );
}

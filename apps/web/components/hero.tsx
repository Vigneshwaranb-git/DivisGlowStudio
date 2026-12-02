"use client";

import Link from "next/link";
import { Pause, Play } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { MediaImage, SampleBadge } from "./media-image";
import type { VideoView } from "@/lib/placeholders";

type Props = {
  video: VideoView | null;
  headline: string;
  subheadline: string;
};

/**
 * Full-bleed hero. The optimised poster image is the LCP element; the muted video fades in on
 * top once it is playing. Respects prefers-reduced-motion and has a pause control (WCAG 2.2.2).
 */
export function Hero({ video, headline, subheadline }: Props) {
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
    <section className={`relative isolate overflow-hidden ${hasMedia ? "min-h-[88svh] bg-plum-dark text-ivory" : "bg-blush/50"}`}>
      {video?.poster && (
        <MediaImage media={video.poster} fill priority sizes="100vw" className="object-[center_25%]" wrapperClassName="absolute inset-0 -z-20" />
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

      <div className={`mx-auto flex max-w-6xl flex-col items-center px-4 text-center ${hasMedia ? "min-h-[88svh] justify-end pb-20 pt-32" : "py-24 md:py-36"}`}>
        <p className={`text-sm font-semibold uppercase tracking-widest ${hasMedia ? "text-gold-light" : "text-plum/70"}`}>
          Salem, Tamil Nadu
        </p>
        <h1 className={`mx-auto mt-4 max-w-4xl text-4xl md:text-6xl ${hasMedia ? "text-ivory" : "text-plum"}`}>{headline}</h1>
        <div className="mx-auto mt-6 h-px w-20 bg-gold" aria-hidden />
        <p className={`mx-auto mt-6 max-w-xl text-lg ${hasMedia ? "text-ivory/90" : "text-ink-muted"}`}>{subheadline}</p>
        <div className="mt-10 flex flex-wrap justify-center gap-4">
          <Link href="/book" className="inline-flex min-h-11 items-center rounded-full bg-gold px-8 text-sm font-semibold text-plum-dark transition hover:bg-gold-light">
            Book Bridal Trial
          </Link>
          <Link
            href="/classes"
            className={`inline-flex min-h-11 items-center rounded-full border px-8 text-sm font-semibold transition ${hasMedia ? "border-ivory text-ivory hover:bg-ivory/10" : "border-plum text-plum hover:bg-blush"}`}
          >
            Join a Class
          </Link>
        </div>
      </div>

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

"use client";

import { useEffect, useId, useRef, useState } from "react";
import { MediaImage } from "./media-image";
import type { BeforeAfter } from "@/lib/slots";

/** Drag (or use arrow keys on) the slider to reveal the "after" look. Native range input = free a11y. */
export function BeforeAfterSlider({ looks }: { looks: BeforeAfter[] }) {
  const [index, setIndex] = useState(0);
  const [pos, setPos] = useState(50);
  const id = useId();
  const wrap = useRef<HTMLDivElement>(null);
  const touched = useRef(false);

  // One gentle sweep when the slider first scrolls into view, so visitors see it is draggable (skipped for reduced motion)
  useEffect(() => {
    const el = wrap.current;
    if (!el || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let raf = 0;
    const io = new IntersectionObserver(
      ([e]) => {
        if (!e?.isIntersecting) return;
        io.disconnect();
        const t0 = performance.now();
        const tick = (now: number) => {
          if (touched.current) return;
          const p = Math.min(1, (now - t0) / 2600);
          setPos(50 + 24 * Math.sin(p * Math.PI * 2));
          if (p < 1) raf = requestAnimationFrame(tick);
          else setPos(50);
        };
        raf = requestAnimationFrame(tick);
      },
      { threshold: 0.6 },
    );
    io.observe(el);
    return () => {
      io.disconnect();
      cancelAnimationFrame(raf);
    };
  }, []);
  const look = looks[index];
  if (!look) return null;
  const sample = look.before.isPlaceholder || look.after.isPlaceholder;

  return (
    <div ref={wrap} onPointerDown={() => (touched.current = true)} onKeyDown={() => (touched.current = true)} className="mx-auto max-w-md">
      <div className="relative aspect-[4/5] select-none overflow-hidden rounded-3xl shadow-lg shadow-black/30">
        <MediaImage media={look.before} fill sizes="(min-width: 768px) 448px, 100vw" wrapperClassName="absolute inset-0" badgeText="Sample: before" />
        <div className="absolute inset-0" style={{ clipPath: `inset(0 0 0 ${pos}%)` }}>
          <MediaImage media={look.after} fill sizes="(min-width: 768px) 448px, 100vw" wrapperClassName="absolute inset-0" badgeText="Sample: after" />
        </div>
        <span className="pointer-events-none absolute bottom-3 left-3 rounded-full bg-black/70 px-3 py-1 text-xs font-semibold text-ivory">
          Before{sample ? " (sample)" : ""}
        </span>
        <span className="pointer-events-none absolute bottom-3 right-3 rounded-full bg-black/70 px-3 py-1 text-xs font-semibold text-ivory">
          After{sample ? " (sample)" : ""}
        </span>
        <div className="pointer-events-none absolute inset-y-0 w-0.5 bg-page shadow" style={{ left: `${pos}%` }} aria-hidden>
          <span className="absolute left-1/2 top-1/2 flex size-10 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full border-2 border-ivory bg-gold/80 text-plum-dark">
            ⇆
          </span>
        </div>
        <label htmlFor={id} className="sr-only">
          Reveal the after look. Move the slider left or right.
        </label>
        <input
          id={id}
          type="range"
          min={0}
          max={100}
          value={pos}
          onChange={(e) => setPos(Number(e.target.value))}
          aria-valuetext={`${100 - pos}% of the after look shown`}
          className="absolute inset-0 h-full w-full cursor-ew-resize opacity-0"
        />
      </div>
      {looks.length > 1 && (
        <div className="mt-4 flex justify-center gap-2" role="group" aria-label="Choose a look">
          {looks.map((l, i) => (
            <button
              key={l.label + i}
              type="button"
              aria-pressed={i === index}
              onClick={() => {
                setIndex(i);
                setPos(50);
              }}
              className={`min-h-11 rounded-full px-4 text-sm font-semibold ${i === index ? "bg-gold text-plum-dark" : "bg-section text-heading"}`}
            >
              {l.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

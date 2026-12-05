"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Section } from "@/components/ui";
import { decide3d, readEnv } from "@/lib/capability";
import { PLEAT_COPY_EN, PLEAT_MODES, pleatAmount, type PleatCopy, type PleatMode } from "@/lib/pleat";

const Pleat3D = dynamic(() => import("./pleat-3d"), { ssr: false });

/** Still illustration (always rendered, works everywhere): three CSS layers that cross-fade with the chosen style. */
function Still({ mode }: { mode: PleatMode }) {
  const layer = "absolute inset-0 transition-opacity duration-500 motion-reduce:transition-none";
  return (
    <div aria-hidden className="absolute inset-0 bg-gradient-to-br from-plum-dark via-plum to-plum-dark">
      <div className={`${layer} bg-[radial-gradient(ellipse_at_30%_25%,color-mix(in_srgb,var(--color-blush)_30%,transparent),transparent_60%),radial-gradient(ellipse_at_75%_80%,color-mix(in_srgb,var(--color-gold)_22%,transparent),transparent_55%)] ${mode === "loose" ? "opacity-100" : "opacity-0"}`} />
      <div className={`${layer} bg-[repeating-linear-gradient(90deg,color-mix(in_srgb,var(--color-blush)_24%,transparent)_0_18px,transparent_18px_52px)] ${mode === "soft" ? "opacity-100" : "opacity-0"}`} />
      <div className={`${layer} bg-[repeating-linear-gradient(90deg,var(--color-gold)_0_2px,color-mix(in_srgb,var(--color-ivory)_16%,transparent)_2px_7px,transparent_7px_24px)] ${mode === "box" ? "opacity-100" : "opacity-0"}`} />
      <div className="absolute inset-x-0 top-0 h-3 bg-gold/80" />
      <div className="absolute inset-x-0 bottom-0 h-3 bg-gold/80" />
    </div>
  );
}

/**
 * Interactive pleating demo. The buttons, the description and the still illustration work for everyone; on capable
 * desktop screens a live 3D silk sheet (lazy-loaded when the section nears the viewport) replaces the illustration.
 * The canvas is decorative (aria-hidden, no text inside).
 */
export function PleatDemo({ copy = PLEAT_COPY_EN, bookHref = "/book", lang }: { copy?: PleatCopy; bookHref?: string; lang?: "ta" }) {
  const [mode, setMode] = useState<PleatMode>("box");
  const [mount, setMount] = useState(false);
  const [ready, setReady] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const amount = useRef(pleatAmount("box"));
  const active = useRef(false);

  useEffect(() => {
    amount.current = pleatAmount(mode);
  }, [mode]);

  // load the 3D chunk only when the section is near the screen and the device qualifies
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    let onScreen = false;
    const update = () => {
      active.current = onScreen && !document.hidden;
    };
    const io = new IntersectionObserver(
      ([e]) => {
        onScreen = e.isIntersecting;
        update();
        if (e.isIntersecting && !mount && decide3d(readEnv()).run) setMount(true);
      },
      { rootMargin: "300px 0px" },
    );
    io.observe(el);
    document.addEventListener("visibilitychange", update);
    return () => {
      io.disconnect();
      document.removeEventListener("visibilitychange", update);
    };
  }, [mount]);

  return (
    <Section id="pleating-demo" tone="blush" eyebrow={copy.eyebrow} title={copy.title} intro={copy.intro}>
      <div lang={lang} className="mx-auto max-w-4xl">
        <div ref={box} className="relative aspect-[16/8] overflow-hidden rounded-3xl bg-plum-dark shadow-xl shadow-black/30 ring-1 ring-gold/40">
          <div className={ready ? "invisible" : ""}>
            <Still mode={mode} />
          </div>
          {mount && (
            <div aria-hidden data-pleat-3d className={`absolute inset-0 transition-opacity duration-700 ${ready ? "opacity-100" : "opacity-0"}`}>
              <Pleat3D amount={amount} active={active} onReady={() => setReady(true)} />
            </div>
          )}
        </div>

        <div role="group" aria-label={copy.group} className="mt-6 flex flex-wrap justify-center gap-3">
          {PLEAT_MODES.map((m) => (
            <button
              key={m.id}
              type="button"
              aria-pressed={mode === m.id}
              onClick={() => setMode(m.id)}
              className={`min-h-11 rounded-full border px-6 text-sm font-semibold transition ${mode === m.id ? "border-gold bg-gold text-plum-dark" : "border-gold/40 bg-surface text-heading hover:border-gold"}`}
            >
              {copy.labels[m.id]}
            </button>
          ))}
        </div>
        <p aria-live="polite" className="mt-4 text-center text-body">{copy.texts[mode]}</p>
        <p className="mt-1 text-center text-sm text-body-muted">{copy.note}</p>
        <div className="mt-6 text-center">
          <Link href={bookHref} className="inline-flex min-h-11 items-center rounded-full bg-gold px-8 text-sm font-semibold text-plum-dark transition hover:bg-gold-light">
            {copy.cta}
          </Link>
        </div>
      </div>
    </Section>
  );
}

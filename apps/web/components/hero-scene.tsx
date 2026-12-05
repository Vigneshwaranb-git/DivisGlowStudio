"use client";

import dynamic from "next/dynamic";
import { useEffect, useRef, useState } from "react";
import { decide3d, readEnv } from "@/lib/capability";
import type { Pointer } from "./hero-3d";

// The 3D chunk (three.js) is only downloaded when the capability check passes; it never ships in the main bundle.
const Hero3D = dynamic(() => import("./hero-3d"), { ssr: false });

/**
 * Optional 3D layer behind the hero text. Renders nothing on the server and nothing until after load + idle, so the
 * hero image and headline stay the LCP. Decorative: aria-hidden, no pointer events, no text inside.
 */
export function HeroScene() {
  const box = useRef<HTMLDivElement>(null);
  const pointer = useRef<Pointer>({ x: 0, y: 0 });
  const active = useRef(false);
  const progress = useRef(0); // how far the visitor has scrolled through the hero (0 to 1)
  const [mount, setMount] = useState(false);
  const [ready, setReady] = useState(false);

  // 1. decide, after first paint
  useEffect(() => {
    let cancelled = false;
    const start = () => {
      if (!cancelled && decide3d(readEnv()).run) setMount(true);
    };
    const idle = () =>
      typeof window.requestIdleCallback === "function" ? window.requestIdleCallback(start, { timeout: 4000 }) : window.setTimeout(start, 2500);
    if (document.readyState === "complete") idle();
    else window.addEventListener("load", idle, { once: true });
    return () => {
      cancelled = true;
      window.removeEventListener("load", idle);
    };
  }, []);

  // 2. while mounted: pause when off screen or tab hidden; track the pointer for parallax
  useEffect(() => {
    if (!mount || !box.current) return;
    let onScreen = true;
    const update = () => {
      active.current = onScreen && !document.hidden;
    };
    const io = new IntersectionObserver(([e]) => {
      onScreen = e.isIntersecting;
      update();
    });
    io.observe(box.current);
    const move = (e: PointerEvent) => {
      pointer.current.x = (e.clientX / window.innerWidth - 0.5) * 2;
      pointer.current.y = (e.clientY / window.innerHeight - 0.5) * 2;
    };
    const onScroll = () => {
      const r = box.current?.getBoundingClientRect();
      if (r && r.height > 0) progress.current = Math.min(1, Math.max(0, -r.top / r.height));
    };
    document.addEventListener("visibilitychange", update);
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("pointermove", move, { passive: true });
    update();
    return () => {
      io.disconnect();
      document.removeEventListener("visibilitychange", update);
      window.removeEventListener("pointermove", move);
      window.removeEventListener("scroll", onScroll);
    };
  }, [mount]);

  if (!mount) return null;
  return (
    <div
      ref={box}
      aria-hidden
      data-hero-3d
      className={`pointer-events-none absolute inset-0 -z-10 transition-opacity duration-1000 ${ready ? "opacity-100" : "opacity-0"}`}
    >
      <Hero3D pointer={pointer} progress={progress} active={active} onReady={() => setReady(true)} />
    </div>
  );
}

"use client";

import { useEffect, useRef } from "react";

/**
 * Fade-up on scroll. Progressive by design: the server renders the content fully visible, and nothing is hidden
 * unless JavaScript runs, the visitor has NOT asked for reduced motion, and the block starts below the fold.
 * (The old framer-motion version rendered `opacity: 0` into the HTML, which React never undoes on hydration, so
 * visitors with reduced motion saw blank sections.) The styles live in globals.css (`.reveal`).
 */
export function Reveal({
  children,
  delay = 0,
  className,
  variant = "up",
}: {
  children: React.ReactNode;
  delay?: number;
  className?: string;
  variant?: "up" | "left" | "right" | "zoom";
}) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    if (!("IntersectionObserver" in window) || el.getBoundingClientRect().top < window.innerHeight) return;
    el.dataset.reveal = "armed";
    const io = new IntersectionObserver(
      ([entry]) => {
        if (!entry?.isIntersecting) return;
        el.dataset.reveal = "in";
        io.disconnect();
      },
      { rootMargin: "0px 0px -60px 0px" },
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);

  return (
    <div ref={ref} data-variant={variant} className={className ? `reveal ${className}` : "reveal"} style={delay ? { transitionDelay: `${delay}s` } : undefined}>
      {children}
    </div>
  );
}

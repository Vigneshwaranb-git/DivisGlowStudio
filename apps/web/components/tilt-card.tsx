"use client";

import { useEffect, useRef } from "react";
import { canTilt } from "@/lib/capability";

const MAX_DEG = 6;

/**
 * Gentle 3D tilt toward the cursor (CSS transforms, no WebGL). Only with a mouse/trackpad and without
 * prefers-reduced-motion; on touch devices and for reduced-motion visitors it renders a plain wrapper.
 * Purely visual: focus, keyboard and screen-reader behaviour of the child are unchanged.
 */
export function TiltCard({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el || !canTilt()) return;
    let raf = 0;
    const set = (rx: number, ry: number) => {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => {
        el.style.setProperty("--rx", `${rx.toFixed(2)}deg`);
        el.style.setProperty("--ry", `${ry.toFixed(2)}deg`);
      });
    };
    const move = (e: PointerEvent) => {
      const r = el.getBoundingClientRect();
      const x = (e.clientX - r.left) / r.width - 0.5;
      const y = (e.clientY - r.top) / r.height - 0.5;
      set(-y * MAX_DEG * 2, x * MAX_DEG * 2);
    };
    const leave = () => set(0, 0);
    el.dataset.tilt = "on";
    el.addEventListener("pointermove", move);
    el.addEventListener("pointerleave", leave);
    return () => {
      cancelAnimationFrame(raf);
      el.removeEventListener("pointermove", move);
      el.removeEventListener("pointerleave", leave);
      delete el.dataset.tilt;
    };
  }, []);

  return (
    <div ref={ref} className={`tilt-card ${className}`}>
      {children}
    </div>
  );
}

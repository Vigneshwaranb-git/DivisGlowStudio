"use client";

import { ChevronLeft, ChevronRight, X } from "lucide-react";
import Image from "next/image";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { MediaImage, SampleBadge } from "../media-image";
import { TiltCard } from "../tilt-card";
import type { MediaView } from "@/lib/media";

export type GridItem = { id: string; category: string; caption: string | null; media: MediaView };

export const CATEGORY_LABELS: Record<string, string> = {
  bridal: "Bridal",
  reception: "Reception",
  engagement: "Engagement",
  party: "Party",
  "saree-draping": "Saree draping",
  students: "Students' work",
  "behind-the-scenes": "Behind the scenes",
};

/** Masonry (CSS columns) + filter chips + accessible <dialog> lightbox. */
export function GalleryGrid({ items }: { items: GridItem[] }) {
  const [category, setCategory] = useState<string>("all");
  const [open, setOpen] = useState<number | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);

  const categories = useMemo(() => [...new Set(items.map((i) => i.category))], [items]);
  const visible = useMemo(() => (category === "all" ? items : items.filter((i) => i.category === category)), [items, category]);

  const close = useCallback(() => dialog.current?.close(), []);
  const step = useCallback(
    (d: number) => setOpen((i) => (i === null ? i : (i + d + visible.length) % visible.length)),
    [visible.length],
  );

  useEffect(() => {
    const el = dialog.current;
    if (!el) return;
    if (open !== null && !el.open) el.showModal();
  }, [open]);

  const current = open !== null ? visible[open] : null;

  return (
    <div>
      {categories.length > 1 && (
        <div className="mb-8 flex flex-wrap justify-center gap-2" role="group" aria-label="Filter by category">
          {["all", ...categories].map((c) => (
            <button
              key={c}
              type="button"
              aria-pressed={category === c}
              onClick={() => setCategory(c)}
              className={`min-h-11 rounded-full px-5 text-sm font-semibold transition ${category === c ? "bg-gold text-plum-dark" : "bg-section text-heading hover:bg-surface-hi"}`}
            >
              {c === "all" ? "All" : (CATEGORY_LABELS[c] ?? c)}
            </button>
          ))}
        </div>
      )}

      <ul className="columns-2 gap-4 md:columns-3">
        {visible.map((item, i) => (
          <li key={item.id} className="depth mb-4 break-inside-avoid">
            <TiltCard>
            <button
              type="button"
              onClick={() => setOpen(i)}
              className="group block w-full overflow-hidden rounded-2xl"
              aria-label={`Open image: ${item.caption ?? item.media.alt}`}
            >
              <MediaImage
                media={item.media}
                sizes="(min-width: 768px) 33vw, 50vw"
                className="transition duration-500 group-hover:scale-[1.03]"
              />
            </button>
            </TiltCard>
          </li>
        ))}
      </ul>
      {visible.length === 0 && <p className="text-center text-body-muted">Nothing here yet.</p>}

      <dialog
        ref={dialog}
        aria-label="Image viewer"
        onClose={() => setOpen(null)}
        onClick={(e) => e.target === dialog.current && close()}
        onKeyDown={(e) => {
          if (e.key === "ArrowRight") step(1);
          if (e.key === "ArrowLeft") step(-1);
        }}
        className="m-auto max-h-[100svh] w-full max-w-5xl bg-transparent p-0 backdrop:bg-plum-dark/90"
      >
        {current && (
          <figure className="relative flex max-h-[100svh] flex-col items-center p-4">
            <div className="relative">
              <Image
                src={current.media.src}
                alt={current.media.alt}
                width={current.media.width}
                height={current.media.height}
                sizes="100vw"
                className="max-h-[80svh] w-auto rounded-xl object-contain"
                {...(current.media.blurDataURL ? { placeholder: "blur" as const, blurDataURL: current.media.blurDataURL } : {})}
              />
              {current.media.isPlaceholder && <SampleBadge credit={current.media.credit} />}
            </div>
            {current.caption && <figcaption className="mt-3 text-center text-ivory">{current.caption}</figcaption>}
            <p className="sr-only" aria-live="polite">
              Image {(open ?? 0) + 1} of {visible.length}
            </p>
          </figure>
        )}
        <button type="button" onClick={close} aria-label="Close" className="absolute right-4 top-4 inline-flex size-11 items-center justify-center rounded-full bg-page/90 text-plum-dark">
          <X className="size-5" aria-hidden />
        </button>
        {visible.length > 1 && (
          <>
            <button type="button" onClick={() => step(-1)} aria-label="Previous image" className="absolute left-4 top-1/2 inline-flex size-11 -translate-y-1/2 items-center justify-center rounded-full bg-page/90 text-plum-dark">
              <ChevronLeft className="size-5" aria-hidden />
            </button>
            <button type="button" onClick={() => step(1)} aria-label="Next image" className="absolute right-4 top-1/2 inline-flex size-11 -translate-y-1/2 items-center justify-center rounded-full bg-page/90 text-plum-dark">
              <ChevronRight className="size-5" aria-hidden />
            </button>
          </>
        )}
      </dialog>
    </div>
  );
}

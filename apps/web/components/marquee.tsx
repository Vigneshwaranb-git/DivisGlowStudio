/** Slow, endless ticker of what the studio does. Pure CSS; a static wrapped row (no motion, no scrolling) for reduced-motion visitors. */
export function Marquee({ items, label }: { items: string[]; label: string }) {
  const row = (hidden: boolean) => (
    <ul className={`flex shrink-0 items-center motion-reduce:flex-wrap motion-reduce:justify-center${hidden ? " motion-reduce:hidden" : ""}`} aria-hidden={hidden || undefined} aria-label={hidden ? undefined : label}>
      {items.map((t) => (
        <li key={t} className="flex items-center whitespace-nowrap">
          <span className="px-6 font-serif text-xl text-ivory md:px-10 md:text-2xl">{t}</span>
          <span aria-hidden className="text-gold">
            ✦
          </span>
        </li>
      ))}
    </ul>
  );
  return (
    <div className="marquee overflow-hidden bg-plum-dark py-4">
      <div className="marquee-track flex w-max motion-reduce:w-auto motion-reduce:justify-center">
        {row(false)}
        {row(true)}
      </div>
    </div>
  );
}

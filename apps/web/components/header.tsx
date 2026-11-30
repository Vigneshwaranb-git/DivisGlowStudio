import Link from "next/link";
import { nav, site } from "@/lib/site";

export function Header() {
  return (
    <header className="sticky top-0 z-50 border-b border-gold-light/60 bg-ivory/90 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4">
        <Link href="/" className="font-serif text-2xl font-bold text-plum">
          {site.name}
        </Link>
        <nav aria-label="Main" className="hidden items-center gap-6 text-sm font-medium md:flex">
          {nav.map((n) => (
            <Link key={n.href} href={n.href} className="text-ink hover:text-plum">
              {n.label}
            </Link>
          ))}
        </nav>
        <Link
          href="/book"
          className="inline-flex min-h-11 items-center rounded-full bg-plum px-5 text-sm font-semibold text-ivory transition hover:bg-plum-dark"
        >
          Book Now
        </Link>
      </div>
    </header>
  );
}

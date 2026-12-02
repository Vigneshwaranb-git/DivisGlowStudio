import Image from "next/image";
import Link from "next/link";
import logo from "@/public/brand/logo-header.png";
import { nav, site } from "@/lib/site";

export function Header() {
  return (
    <header className="site-header sticky top-0 z-50 border-b border-gold-light/60 bg-ivory/90 backdrop-blur transition-shadow">
      <div className="site-header-inner mx-auto flex h-20 max-w-6xl items-center justify-between gap-4 px-4 md:h-24">
        <Link href="/" aria-label={`${site.name}: home`} className="shrink-0">
          <Image
            src={logo}
            alt={site.name}
            priority
            sizes="(min-width: 768px) 120px, 96px"
            className="site-logo h-14 w-auto md:h-[4.5rem]"
          />
        </Link>
        <nav aria-label="Main" className="hidden items-center gap-6 text-sm font-medium md:flex">
          {nav.map((n) => (
            <Link key={n.href} href={n.href} className="nav-link text-ink hover:text-plum">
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

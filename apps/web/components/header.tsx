import Image from "next/image";
import Link from "next/link";
import logo from "@/public/brand/logo-light.png";
import { HeaderNav } from "@/components/header-nav";
import { site } from "@/lib/site";

export function Header() {
  return (
    <header className="theme-dark site-header sticky top-0 z-50 border-b border-line bg-page/95 backdrop-blur-md transition-shadow">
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
        <HeaderNav />
      </div>
    </header>
  );
}

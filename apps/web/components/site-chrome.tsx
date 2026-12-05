"use client";

import { usePathname } from "next/navigation";
import { isDarkPath } from "@/lib/theme";

/** Public header/footer/mobile bar are hidden inside /admin, which has its own shell. */
export function SiteChrome({
  banner,
  header,
  footer,
  actions,
  children,
}: {
  banner: React.ReactNode;
  header: React.ReactNode;
  footer: React.ReactNode;
  actions: React.ReactNode;
  children: React.ReactNode;
}) {
  const path = usePathname() ?? "";
  if (path.startsWith("/admin")) return <main id="main">{children}</main>;
  const dark = isDarkPath(path);
  return (
    <>
      {banner}
      {header}
      <main id="main" className={dark ? "theme-dark bg-page text-body" : undefined}>
        {children}
      </main>
      {footer}
      {actions}
    </>
  );
}

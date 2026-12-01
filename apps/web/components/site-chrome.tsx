"use client";

import { usePathname } from "next/navigation";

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
  const admin = (usePathname() ?? "").startsWith("/admin");
  if (admin) return <main id="main">{children}</main>;
  return (
    <>
      {banner}
      {header}
      <main id="main">{children}</main>
      {footer}
      {actions}
    </>
  );
}

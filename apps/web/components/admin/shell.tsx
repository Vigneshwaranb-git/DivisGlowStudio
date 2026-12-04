"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { DialogProvider } from "./dialogs";
import { adminLogout, adminMe } from "@/lib/admin-api";

const NAV: { href: string; label: string; owner?: boolean }[] = [
  { href: "/admin", label: "Bookings" },
  { href: "/admin/calendar", label: "Calendar" },
  { href: "/admin/enquiries", label: "Enquiries" },
  { href: "/admin/notifications", label: "Notifications" },
  { href: "/admin/reports", label: "Reports" },
  { href: "/admin/security", label: "Security" },
  { href: "/admin/gallery", label: "Gallery" },
  { href: "/admin/reviews", label: "Reviews" },
  { href: "/admin/faqs", label: "FAQs" },
  { href: "/admin/tamil", label: "Tamil text" },
  { href: "/admin/services", label: "Services", owner: true },
  { href: "/admin/areas", label: "Area pages", owner: true },
  { href: "/admin/blog", label: "Blog", owner: true },
  { href: "/admin/agents", label: "Agents", owner: true },
  { href: "/admin/classes", label: "Classes", owner: true },
  { href: "/admin/lessons", label: "Class videos", owner: true },
  { href: "/admin/coupons", label: "Coupons", owner: true },
  { href: "/admin/settings", label: "Site content", owner: true },
  { href: "/admin/users", label: "Users", owner: true },
];

export function AdminShell({ children }: { children: React.ReactNode }) {
  const path = usePathname() ?? "";
  const router = useRouter();
  const [me, setMe] = useState<{ name: string; role: string } | null>(null);
  const login = path === "/admin/login";

  useEffect(() => {
    if (login) return;
    adminMe().then(setMe).catch(() => router.replace(`/admin/login?next=${encodeURIComponent(path)}`));
  }, [login, path, router]);

  if (login) return <DialogProvider>{children}</DialogProvider>;
  const links = NAV.filter((n) => !n.owner || me?.role === "owner");
  return (
    <DialogProvider>
      <div className="min-h-svh bg-ivory md:flex">
        <aside className="bg-plum text-ivory md:min-h-svh md:w-56 md:shrink-0">
          <div className="flex items-center justify-between px-4 py-4 md:block">
            <p className="font-serif text-xl font-bold">Studio admin</p>
            {me && <p className="text-xs text-gold-light">{me.name} · {me.role}</p>}
          </div>
          <nav aria-label="Admin" className="flex gap-1 overflow-x-auto px-2 pb-3 md:flex-col md:pb-0">
            {links.map((n) => {
              const active = n.href === "/admin" ? path === "/admin" : path.startsWith(n.href);
              return (
                <Link key={n.href} href={n.href} aria-current={active ? "page" : undefined} className={`inline-flex min-h-11 items-center whitespace-nowrap rounded-xl px-4 text-sm font-semibold ${active ? "bg-ivory text-plum" : "hover:bg-plum-dark"}`}>
                  {n.label}
                </Link>
              );
            })}
          </nav>
          <div className="hidden px-4 py-4 md:block">
            <button onClick={async () => { await adminLogout(); router.replace("/admin/login"); }} className="min-h-11 w-full rounded-xl border border-gold-light/60 text-sm font-semibold hover:bg-plum-dark">Sign out</button>
            <Link href="/" className="mt-2 block text-center text-xs text-gold-light underline">View site</Link>
          </div>
        </aside>
        <div className="min-w-0 flex-1 p-4 md:p-8">{children}</div>
      </div>
    </DialogProvider>
  );
}

import Link from "next/link";
import { site } from "@/lib/site";

const policies = [
  { href: "/policies/cancellation", label: "Cancellation & Refunds" },
  { href: "/policies/privacy", label: "Privacy" },
  { href: "/policies/terms", label: "Terms" },
];

export function Footer() {
  return (
    <footer className="bg-plum text-ivory">
      <div className="mx-auto grid max-w-6xl gap-8 px-4 py-12 md:grid-cols-3">
        <div>
          <p className="font-serif text-2xl font-bold">{site.name}</p>
          <p className="mt-2 text-sm text-gold-light">{site.tagline}</p>
          <p className="mt-4 text-sm">{site.city}</p>
        </div>
        <nav aria-label="Footer" className="text-sm">
          <p className="mb-3 font-semibold text-gold-light">Explore</p>
          <ul className="space-y-2">
            <li><Link href="/faq">FAQ</Link></li>
            <li><Link href="/contact">Contact</Link></li>
            <li><Link href="/book">Book</Link></li>
          </ul>
        </nav>
        <nav aria-label="Policies" className="text-sm">
          <p className="mb-3 font-semibold text-gold-light">Policies</p>
          <ul className="space-y-2">
            {policies.map((p) => (
              <li key={p.href}><Link href={p.href}>{p.label}</Link></li>
            ))}
          </ul>
        </nav>
      </div>
      <div className="border-t border-gold/30 py-4 text-center text-xs text-gold-light">
        © {new Date().getFullYear()} {site.name}. All rights reserved.
      </div>
    </footer>
  );
}

import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { Card } from "./ui";
import { formatPrice, type Service } from "@/lib/content";

export function ServiceCard({ s }: { s: Service }) {
  const price = formatPrice(s.pricePaise);
  return (
    <Card className="flex h-full flex-col">
      <h3 className="text-2xl text-plum">{s.name}</h3>
      <p className="mt-2 flex-1 text-ink-muted">{s.short}</p>
      {price && <p className="mt-4 font-semibold text-plum">{price}</p>}
      <Link
        href={s.href}
        className="mt-5 inline-flex min-h-11 items-center gap-2 text-sm font-semibold text-plum hover:text-plum-dark"
      >
        Learn more <ArrowRight className="size-4 text-gold" aria-hidden />
      </Link>
    </Card>
  );
}

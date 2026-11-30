import Link from "next/link";
import { whatsappLink } from "@/lib/site";

const base = "flex min-h-11 flex-1 items-center justify-center text-sm font-semibold";

/** Mobile bottom bar (Call · WhatsApp · Book). Call/WhatsApp render only once numbers are configured. */
export function FloatingActions() {
  const wa = whatsappLink("Hi! I'd like to know more about your services.");
  const tel = process.env.NEXT_PUBLIC_PHONE_NUMBER;
  return (
    <div className="fixed inset-x-0 bottom-0 z-50 flex divide-x divide-gold/30 bg-plum text-ivory md:hidden">
      {tel && (
        <a href={`tel:${tel}`} className={base}>
          Call
        </a>
      )}
      {wa && (
        <a href={wa} className={base} target="_blank" rel="noopener noreferrer">
          WhatsApp
        </a>
      )}
      <Link href="/book" className={`${base} bg-gold text-plum-dark`}>
        Book
      </Link>
    </div>
  );
}

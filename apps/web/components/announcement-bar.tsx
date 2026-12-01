import Link from "next/link";
import type { SiteSettings } from "@/lib/types";

export function AnnouncementBar({ settings }: { settings: SiteSettings }) {
  const a = settings.announcement;
  if (!a?.text) return null;
  const text = <span className="font-medium">{a.text}</span>;
  return (
    <div className="bg-gold-light/60 py-2 text-center text-sm text-plum-dark">
      {a.href ? (
        <Link href={a.href} className="underline underline-offset-2">
          {text}
        </Link>
      ) : (
        text
      )}
    </div>
  );
}

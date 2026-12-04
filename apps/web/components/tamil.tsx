import type { Metadata } from "next";
import { TAMIL_REVIEWED, ta } from "@/lib/i18n";

/** Wraps a Tamil page: sets the language, applies the Tamil font, and shows a draft note until the copy is reviewed. */
export function TamilPage({ children }: { children: React.ReactNode }) {
  return (
    <div lang="ta">
      {!TAMIL_REVIEWED && (
        <p role="note" className="bg-gold-light/40 px-4 py-2 text-center text-sm">
          {ta("draft.note")} {ta("draft.english_only")}
        </p>
      )}
      {children}
    </div>
  );
}

/** Metadata for a Tamil page: links to its English twin, and stays out of search results while it is a draft. */
export function tamilMeta(path: string, title: string, description: string): Metadata {
  const en = path === "/ta" ? "/" : path.slice(3);
  return {
    title,
    description,
    alternates: { canonical: path, languages: { "en-IN": en, "ta-IN": path } },
    openGraph: { locale: "ta_IN", url: path },
    ...(!TAMIL_REVIEWED && { robots: { index: false, follow: true } }),
  };
}

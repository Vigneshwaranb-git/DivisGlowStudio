export function formatRupees(paise: number): string {
  return `₹${new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 }).format(paise / 100)}`;
}

/** "From ₹10,000" or null when the price is on enquiry. Money is integer paise. */
export function priceFrom(paise: number | null | undefined, label = "From"): string | null {
  return paise == null ? null : `${label} ${formatRupees(paise)}`;
}

export function formatDateTime(iso: string): string {
  return new Date(iso).toLocaleString("en-IN", { dateStyle: "long", timeStyle: "short", timeZone: "Asia/Kolkata" });
}

export function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString("en-IN", { dateStyle: "long", timeZone: "Asia/Kolkata" });
}

/** Split admin-written text into paragraphs (rendered as plain text, never as HTML). */
export function paragraphs(text: string | null | undefined): string[] {
  return (text ?? "").split(/\n\s*\n/).map((p) => p.trim()).filter(Boolean);
}

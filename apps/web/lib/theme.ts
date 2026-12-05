/**
 * Which pages use the dark luxury look. The header and footer are always dark; the page body is dark only on
 * marketing pages. Booking, payment, student, blog, legal and referral pages keep the light design (admin has its own shell).
 */
const DARK_PREFIXES = ["/bridal", "/services", "/classes", "/gallery", "/reviews", "/about", "/contact", "/faq", "/areas"];
const LIGHT_UNDER_TA = ["/ta/blog"];

export function isDarkPath(pathname: string): boolean {
  const p = pathname.split("?")[0].replace(/\/+$/, "") || "/";
  if (p === "/") return true;
  if (p === "/ta" || p.startsWith("/ta/")) return !LIGHT_UNDER_TA.some((x) => p === x || p.startsWith(x + "/"));
  return DARK_PREFIXES.some((x) => p === x || p.startsWith(x + "/") || p.startsWith(x + "-"));
}

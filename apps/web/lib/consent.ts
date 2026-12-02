/** Cookie consent (India DPDP Act 2023 + common practice): analytics and marketing are OFF until the visitor accepts. */

export type Consent = "granted" | "denied" | null;

const COOKIE = "dgs_consent";
const CHANGE = "dgs:consent";
export const OPEN_SETTINGS = "dgs:consent-open";

export function getConsent(): Consent {
  if (typeof document === "undefined") return null;
  const m = document.cookie.match(/(?:^|; )dgs_consent=(granted|denied)/);
  return (m?.[1] as Consent | undefined) ?? null;
}

// Cookies set by Google Analytics and the Meta Pixel: removed when consent is withdrawn.
const TRACKING_COOKIE = /^(_ga|_gid|_gat|_gcl_|_fbp|_fbc)/;

function clearTrackingCookies() {
  const host = location.hostname;
  const parts = host.split(".");
  const domains = [host, `.${host}`, ...(parts.length > 2 ? [`.${parts.slice(-2).join(".")}`] : [])];
  for (const raw of document.cookie.split("; ")) {
    const name = raw.split("=")[0];
    if (!TRACKING_COOKIE.test(name)) continue;
    document.cookie = `${name}=; Max-Age=0; Path=/`;
    for (const d of domains) document.cookie = `${name}=; Max-Age=0; Path=/; Domain=${d}`;
  }
}

export function setConsent(value: "granted" | "denied") {
  const secure = location.protocol === "https:" ? "; Secure" : "";
  document.cookie = `${COOKIE}=${value}; Max-Age=${60 * 60 * 24 * 180}; Path=/; SameSite=Lax${secure}`;
  if (value === "denied") clearTrackingCookies();
  window.dispatchEvent(new CustomEvent<Consent>(CHANGE, { detail: value }));
}

export function onConsentChange(cb: (c: Consent) => void): () => void {
  const handler = (e: Event) => cb((e as CustomEvent<Consent>).detail);
  window.addEventListener(CHANGE, handler);
  return () => window.removeEventListener(CHANGE, handler);
}

/** Re-open the banner (footer "Cookie settings" link) so a visitor can change their mind. */
export function openConsentSettings() {
  window.dispatchEvent(new Event(OPEN_SETTINGS));
}

import { getConsent } from "./consent";

/**
 * Where did this visitor come from? Captured once per browser session (sessionStorage, no cookie) from the landing
 * URL's UTM parameters and the referrer, and sent with a booking or enquiry so the admin can see which Instagram post
 * or ad brought the client. Identifiers that follow a person across sites (Meta browser id, click ids) are included
 * only when the visitor accepted analytics cookies.
 */
const KEY = "dgs:attr";
const PARAMS = ["utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term", "fbclid", "gclid"] as const;

type Attribution = Partial<Record<(typeof PARAMS)[number], string>> & {
  referrer?: string;
  landing_path?: string;
  captured_at?: number;
};

function read(): Attribution | null {
  try {
    const raw = sessionStorage.getItem(KEY);
    return raw ? (JSON.parse(raw) as Attribution) : null;
  } catch {
    return null;
  }
}

export function captureAttribution() {
  try {
    const q = new URLSearchParams(location.search);
    const fromUrl: Attribution = {};
    for (const k of PARAMS) {
      const v = q.get(k);
      if (v) fromUrl[k] = v.slice(0, 200);
    }
    const hasCampaign = Object.keys(fromUrl).length > 0;
    if (read() && !hasCampaign) return; // keep the first touch unless a new campaign link arrives
    let referrer: string | undefined;
    if (document.referrer) {
      const r = new URL(document.referrer);
      if (r.origin !== location.origin) referrer = `${r.origin}${r.pathname}`.slice(0, 300);
    }
    sessionStorage.setItem(KEY, JSON.stringify({ ...fromUrl, referrer, landing_path: location.pathname, captured_at: Date.now() }));
  } catch {
    /* storage blocked: attribution is best-effort */
  }
}

const cookie = (name: string) => document.cookie.match(new RegExp(`(?:^|; )${name}=([^;]*)`))?.[1];

/** The `tracking` object sent to the API. `eventId` lets the server reuse the browser Pixel's event id. */
export function getTracking(eventId?: string): Record<string, unknown> {
  const a = read() ?? {};
  const consent = getConsent() === "granted";
  const out: Record<string, unknown> = { ...a, consent };
  if (!consent) {
    for (const k of ["fbclid", "gclid", "captured_at"]) delete out[k];
    return out;
  }
  const fbp = cookie("_fbp");
  const fbc = cookie("_fbc");
  if (fbp) out.fbp = fbp;
  if (fbc) out.fbc = fbc;
  if (eventId) out.event_id = eventId;
  return out;
}

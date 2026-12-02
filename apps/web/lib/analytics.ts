import { getConsent } from "./consent";

/** Spec section 15 events. Nothing is loaded or sent unless the visitor accepted analytics cookies. */
export type AnalyticsEvent =
  | "view_package"
  | "click_whatsapp"
  | "click_call"
  | "begin_booking"
  | "select_date"
  | "add_payment_info"
  | "booking_confirmed"
  | "class_enrol"
  | "enquiry_submitted";

// Public ids come from the environment and are validated because they are used in script URLs.
const GA = process.env.NEXT_PUBLIC_GA_MEASUREMENT_ID ?? "";
const PIXEL = process.env.NEXT_PUBLIC_META_PIXEL_ID ?? "";
export const GA_ID = /^G-[A-Z0-9]{4,20}$/.test(GA) ? GA : "";
export const PIXEL_ID = /^\d{5,20}$/.test(PIXEL) ? PIXEL : "";
export const analyticsConfigured = Boolean(GA_ID || PIXEL_ID);

type Params = Record<string, string | number | boolean | undefined>;
type Fbq = ((...args: unknown[]) => void) & {
  callMethod?: (...args: unknown[]) => void;
  queue: unknown[];
  push: unknown;
  loaded: boolean;
  version: string;
};

declare global {
  interface Window {
    dataLayer?: unknown[];
    gtag?: (...args: unknown[]) => void;
    fbq?: Fbq;
    _fbq?: Fbq;
    [key: `ga-disable-${string}`]: boolean | undefined;
  }
}

// Meta standard events where one fits; the rest are custom.
const META: Record<AnalyticsEvent, ["track" | "trackCustom", string]> = {
  view_package: ["track", "ViewContent"],
  click_whatsapp: ["track", "Contact"],
  click_call: ["track", "Contact"],
  begin_booking: ["track", "InitiateCheckout"],
  select_date: ["trackCustom", "SelectDate"],
  add_payment_info: ["track", "AddPaymentInfo"],
  booking_confirmed: ["track", "Purchase"],
  class_enrol: ["trackCustom", "ClassEnrol"],
  enquiry_submitted: ["track", "Lead"],
};

function addScript(src: string) {
  const s = document.createElement("script");
  s.async = true;
  s.src = src;
  document.head.appendChild(s);
}

let loaded = false;

/** Load GA4 and the Meta Pixel. Call only after consent. Idempotent. Mirrors the vendors' own install snippets. */
export function loadVendors() {
  if (loaded || typeof window === "undefined" || !analyticsConfigured) return;
  loaded = true;
  if (GA_ID) {
    window[`ga-disable-${GA_ID}`] = false;
    window.dataLayer = window.dataLayer || [];
    window.gtag = function gtag(...args: unknown[]) {
      (window.dataLayer as unknown[]).push(args); // gtag.js reads `arguments` objects; arrays are accepted too
    };
    addScript(`https://www.googletagmanager.com/gtag/js?id=${GA_ID}`);
    window.gtag("js", new Date());
    window.gtag("config", GA_ID);
  }
  if (PIXEL_ID) {
    if (!window.fbq) {
      const fbq = ((...args: unknown[]) => {
        if (fbq.callMethod) fbq.callMethod(...args);
        else fbq.queue.push(args);
      }) as Fbq;
      fbq.push = fbq;
      fbq.loaded = true;
      fbq.version = "2.0";
      fbq.queue = [];
      window.fbq = window._fbq = fbq;
      addScript("https://connect.facebook.net/en_US/fbevents.js");
    }
    window.fbq("init", PIXEL_ID);
    window.fbq("track", "PageView");
  }
}

/** Withdrawn consent: stop sending (a full reload also stops the vendors loading again). */
export function disableVendors() {
  if (typeof window === "undefined") return;
  if (GA_ID) window[`ga-disable-${GA_ID}`] = true;
  window.fbq?.("consent", "revoke");
}

export function pageView() {
  if (getConsent() === "granted") window.fbq?.("track", "PageView");
}

/** `eventId` is shared with the server-side Conversions API call so Meta counts the conversion once. */
export function track(name: AnalyticsEvent, params: Params = {}, eventId?: string) {
  if (typeof window === "undefined" || getConsent() !== "granted" || !analyticsConfigured) return;
  loadVendors();
  if (GA_ID) {
    window.gtag?.("event", name, params);
    if (name === "booking_confirmed") {
      // GA4's standard ecommerce event, so revenue appears in its built-in reports (deduplicated by transaction_id)
      window.gtag?.("event", "purchase", {
        transaction_id: params.transaction_id,
        value: params.value,
        currency: params.currency ?? "INR",
      });
    }
  }
  if (PIXEL_ID) {
    const [kind, fbName] = META[name];
    const data = { ...params, ...(params.value !== undefined ? { currency: params.currency ?? "INR" } : {}) };
    window.fbq?.(kind, fbName, data, eventId ? { eventID: eventId } : undefined);
  }
}

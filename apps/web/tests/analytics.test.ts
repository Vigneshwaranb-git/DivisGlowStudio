import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

/** Minimal browser fakes: just enough of document.cookie, sessionStorage, location and window for the analytics code. */
function installBrowser(url = "https://site.test/bridal", referrer = "") {
  const cookies = new Map<string, string>();
  const scripts: { src: string }[] = [];
  const store = new Map<string, string>();
  const location = new URL(url);
  const events: Event[] = [];
  const doc = {
    get cookie() {
      return [...cookies].map(([k, v]) => `${k}=${v}`).join("; ");
    },
    set cookie(v: string) {
      const [pair, ...attrs] = v.split("; ");
      const [k, ...rest] = pair.split("=");
      if (attrs.includes("Max-Age=0")) cookies.delete(k);
      else cookies.set(k, rest.join("="));
    },
    referrer,
    createElement: () => ({ src: "", async: false }),
    head: { appendChild: (s: { src: string }) => scripts.push(s) },
  };
  const win: Record<string, unknown> = { location, dispatchEvent: (e: Event) => events.push(e) };
  vi.stubGlobal("document", doc);
  vi.stubGlobal("window", win);
  vi.stubGlobal("location", location);
  vi.stubGlobal("CustomEvent", class { constructor(public type: string, public init?: { detail: unknown }) {} get detail() { return this.init?.detail; } });
  vi.stubGlobal("sessionStorage", { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => void store.set(k, v) });
  return { cookies, scripts, store, win, events, location };
}

async function load(env: Record<string, string> = {}) {
  vi.resetModules();
  for (const k of ["NEXT_PUBLIC_GA_MEASUREMENT_ID", "NEXT_PUBLIC_META_PIXEL_ID"]) delete process.env[k];
  Object.assign(process.env, env);
  return {
    consent: await import("@/lib/consent"),
    attribution: await import("@/lib/attribution"),
    analytics: await import("@/lib/analytics"),
  };
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("consent", () => {
  it("is undecided until the visitor chooses, then remembers the choice in a first-party cookie", async () => {
    const b = installBrowser();
    const { consent } = await load();
    expect(consent.getConsent()).toBeNull();
    consent.setConsent("granted");
    expect(consent.getConsent()).toBe("granted");
    expect(b.cookies.get("dgs_consent")).toBe("granted");
    consent.setConsent("denied");
    expect(consent.getConsent()).toBe("denied");
  });

  it("removes Google and Meta cookies when consent is withdrawn", async () => {
    const b = installBrowser();
    const { consent } = await load();
    b.cookies.set("_ga", "x");
    b.cookies.set("_ga_ABC", "y");
    b.cookies.set("_fbp", "z");
    b.cookies.set("session", "keep");
    consent.setConsent("denied");
    expect([...b.cookies.keys()].sort()).toEqual(["dgs_consent", "session"]);
  });
});

describe("attribution", () => {
  beforeEach(() => {
    vi.useRealTimers();
  });

  it("captures UTM parameters and an external referrer once, as first touch", async () => {
    installBrowser("https://site.test/bridal?utm_source=instagram&utm_campaign=season&fbclid=ABC", "https://l.instagram.com/out?u=1");
    const { attribution } = await load();
    attribution.captureAttribution();
    const t = attribution.getTracking();
    expect(t).toMatchObject({ utm_source: "instagram", utm_campaign: "season", landing_path: "/bridal", referrer: "https://l.instagram.com/out" });
    expect(t.consent).toBe(false);
    // later pages without campaign parameters do not overwrite the first touch
    vi.stubGlobal("location", new URL("https://site.test/contact"));
    attribution.captureAttribution();
    expect(attribution.getTracking().landing_path).toBe("/bridal");
  });

  it("ignores same-site referrers and sends no cross-site identifiers without consent", async () => {
    installBrowser("https://site.test/?gclid=G1&fbclid=F1", "https://site.test/earlier");
    const { attribution } = await load();
    attribution.captureAttribution();
    const t = attribution.getTracking("evt-1");
    expect(t.referrer).toBeUndefined();
    expect(t).not.toHaveProperty("fbclid");
    expect(t).not.toHaveProperty("gclid");
    expect(t).not.toHaveProperty("event_id");
    expect(t.consent).toBe(false);
  });

  it("includes the Meta ids and the shared event id once consent is granted", async () => {
    const b = installBrowser("https://site.test/?fbclid=F1");
    const { attribution, consent } = await load();
    attribution.captureAttribution();
    b.cookies.set("_fbp", "fb.1.1.2");
    consent.setConsent("granted");
    const t = attribution.getTracking("evt-1");
    expect(t).toMatchObject({ consent: true, fbp: "fb.1.1.2", fbclid: "F1", event_id: "evt-1" });
  });
});

describe("analytics events", () => {
  const ENV = { NEXT_PUBLIC_GA_MEASUREMENT_ID: "G-TEST123456", NEXT_PUBLIC_META_PIXEL_ID: "1234567890" };

  it("does nothing and loads nothing without consent", async () => {
    const b = installBrowser();
    const { analytics } = await load(ENV);
    analytics.track("click_call");
    expect(b.scripts).toHaveLength(0);
    expect(b.win.gtag).toBeUndefined();
    expect(b.win.fbq).toBeUndefined();
  });

  it("is inert when no ids are configured", async () => {
    const b = installBrowser();
    const { analytics, consent } = await load();
    consent.setConsent("granted");
    expect(analytics.analyticsConfigured).toBe(false);
    analytics.track("click_call");
    expect(b.scripts).toHaveLength(0);
  });

  it("rejects malformed ids so nothing odd is written into a script URL", async () => {
    const { analytics } = await load({ NEXT_PUBLIC_GA_MEASUREMENT_ID: "G-X'><script>", NEXT_PUBLIC_META_PIXEL_ID: "12ab" });
    expect(analytics.GA_ID).toBe("");
    expect(analytics.PIXEL_ID).toBe("");
  });

  it("after consent: loads each vendor once and forwards events with the shared event id", async () => {
    const b = installBrowser();
    const { analytics, consent } = await load(ENV);
    consent.setConsent("granted");
    const fbCalls: unknown[][] = [];
    analytics.track("click_whatsapp", { location: "header" });
    analytics.track("click_call");
    expect(b.scripts.map((s) => s.src)).toEqual([
      "https://www.googletagmanager.com/gtag/js?id=G-TEST123456",
      "https://connect.facebook.net/en_US/fbevents.js",
    ]);
    const fbq = b.win.fbq as { queue: unknown[][] };
    fbCalls.push(...fbq.queue);
    expect(fbCalls[0]).toEqual(["init", "1234567890"]);
    expect(fbCalls[1]).toEqual(["track", "PageView"]);
    expect(fbCalls[2]).toEqual(["track", "Contact", { location: "header" }, undefined]);
    const dl = b.win.dataLayer as unknown[][];
    expect(dl.some((a) => a[0] === "event" && a[1] === "click_whatsapp")).toBe(true);
  });

  it("booking_confirmed sends GA purchase and a Meta Purchase carrying the event id and rupee value", async () => {
    const b = installBrowser();
    const { analytics, consent } = await load(ENV);
    consent.setConsent("granted");
    analytics.track("booking_confirmed", { transaction_id: "DGS-26-00001", value: 3000, currency: "INR" }, "booking_confirmed:DGS-26-00001");
    const dl = b.win.dataLayer as unknown[][];
    expect(dl).toContainEqual(["event", "purchase", { transaction_id: "DGS-26-00001", value: 3000, currency: "INR" }]);
    const fbq = b.win.fbq as { queue: unknown[][] };
    expect(fbq.queue).toContainEqual([
      "track",
      "Purchase",
      { transaction_id: "DGS-26-00001", value: 3000, currency: "INR" },
      { eventID: "booking_confirmed:DGS-26-00001" },
    ]);
  });

  it("withdrawing consent disables GA and revokes the Pixel", async () => {
    const b = installBrowser();
    const { analytics, consent } = await load(ENV);
    consent.setConsent("granted");
    analytics.loadVendors();
    analytics.disableVendors();
    expect(b.win["ga-disable-G-TEST123456"]).toBe(true);
    expect((b.win.fbq as { queue: unknown[][] }).queue).toContainEqual(["consent", "revoke"]);
    consent.setConsent("denied");
    analytics.track("click_call");
    const dl = b.win.dataLayer as unknown[][];
    expect(dl.filter((a) => a[1] === "click_call")).toHaveLength(0);
  });
});

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const noStore = vi.fn();
vi.mock("next/cache", () => ({ unstable_noStore: noStore }));

beforeEach(() => noStore.mockClear());

async function load(phase?: string) {
  vi.resetModules();
  if (phase) process.env.NEXT_PHASE = phase;
  else delete process.env.NEXT_PHASE;
  process.env.API_INTERNAL_URL = "http://api.test/api/v1";
  return import("@/lib/api");
}

afterEach(() => {
  vi.unstubAllGlobals();
  delete process.env.NEXT_PHASE;
});

describe("apiGet", () => {
  it("tags requests for ISR and parses JSON", async () => {
    const fetchMock = vi.fn(async () => new Response(JSON.stringify([{ slug: "a" }]), { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);
    const { getServices } = await load();
    expect(await getServices()).toEqual([{ slug: "a" }]);
    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, { next: { tags: string[]; revalidate: number } }];
    expect(url).toBe("http://api.test/api/v1/services");
    expect(init.next).toEqual({ revalidate: 300, tags: ["services"] });
  });

  it("FAILS SOFT at runtime: returns the fallback instead of throwing (no more 500s)", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response("boom", { status: 500 })));
    vi.spyOn(console, "error").mockImplementation(() => {});
    const { getServices, getClasses, getTestimonials, getFaqs, getSettings, getInstagram, getGallery } = await load();
    expect(await getServices()).toEqual([]);
    expect(await getClasses()).toEqual([]);
    expect(await getTestimonials()).toEqual([]);
    expect(await getFaqs()).toEqual([]);
    expect(await getSettings()).toEqual({});
    expect(await getInstagram()).toEqual({ username: null, items: [] });
    expect((await getGallery()).items).toEqual([]);
  });

  it("survives a network failure (API down) the same way", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => { throw new TypeError("fetch failed"); }));
    vi.spyOn(console, "error").mockImplementation(() => {});
    const { getServices, getSettings } = await load();
    expect(await getServices()).toEqual([]);
    expect(await getSettings()).toEqual({});
  });

  it("opts the degraded render out of caching so the broken page is not stored", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response("x", { status: 503 })));
    vi.spyOn(console, "error").mockImplementation(() => {});
    const { getServices } = await load();
    await getServices();
    expect(noStore).toHaveBeenCalled();
  });

  it("does NOT call noStore for healthy responses or during the build", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response("[]", { status: 200 })));
    const ok = await load();
    await ok.getServices();
    expect(noStore).not.toHaveBeenCalled();
    vi.stubGlobal("fetch", vi.fn(async () => { throw new Error("down"); }));
    vi.spyOn(console, "error").mockImplementation(() => {});
    const build = await load("phase-production-build");
    await build.getServices();
    expect(noStore).not.toHaveBeenCalled(); // keeps pages static/ISR at build time
  });

  it("uses the fallback during `next build` when the API is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => { throw new Error("ECONNREFUSED"); }));
    const { getServices, getSettings, getInstagram } = await load("phase-production-build");
    expect(await getServices()).toEqual([]);
    expect(await getSettings()).toEqual({});
    expect(await getInstagram()).toEqual({ username: null, items: [] });
  });

  it("distinguishes missing (404) from down for detail lookups, and encodes the slug", async () => {
    const fetchMock = vi.fn(async () => new Response("{}", { status: 404 }));
    vi.stubGlobal("fetch", fetchMock);
    const { getService } = await load();
    expect(await getService("a/b?x")).toEqual({ state: "missing" });
    expect((fetchMock.mock.calls[0] as unknown as [string])[0]).toContain("/services/a%2Fb%3Fx");
    vi.spyOn(console, "error").mockImplementation(() => {});
    vi.stubGlobal("fetch", vi.fn(async () => new Response("x", { status: 502 })));
    expect(await (await load()).getService("a")).toEqual({ state: "down" });
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ slug: "a" }), { status: 200 })));
    expect(await (await load()).getService("a")).toEqual({ state: "ok", data: { slug: "a" } });
  });

  it("settings failures never break the site chrome", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response("x", { status: 503 })));
    vi.spyOn(console, "error").mockImplementation(() => {});
    const { getSettingsSafe } = await load();
    expect(await getSettingsSafe()).toEqual({});
  });
});

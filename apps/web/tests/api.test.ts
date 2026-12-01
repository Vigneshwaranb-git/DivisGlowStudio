import { afterEach, describe, expect, it, vi } from "vitest";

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

  it("THROWS at runtime so ISR keeps the last good page", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response("boom", { status: 500 })));
    const { getServices } = await load();
    await expect(getServices()).rejects.toThrow(/500/);
  });

  it("uses the fallback during `next build` when the API is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => { throw new Error("ECONNREFUSED"); }));
    const { getServices, getSettings, getInstagram } = await load("phase-production-build");
    expect(await getServices()).toEqual([]);
    expect(await getSettings()).toEqual({});
    expect(await getInstagram()).toEqual({ username: null, items: [] });
  });

  it("maps 404 to null for detail lookups and encodes the slug", async () => {
    const fetchMock = vi.fn(async () => new Response("{}", { status: 404 }));
    vi.stubGlobal("fetch", fetchMock);
    const { getService } = await load();
    expect(await getService("a/b?x")).toBeNull();
    expect((fetchMock.mock.calls[0] as unknown as [string])[0]).toContain("/services/a%2Fb%3Fx");
  });

  it("settings failures never break the site chrome", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response("x", { status: 503 })));
    vi.spyOn(console, "error").mockImplementation(() => {});
    const { getSettingsSafe } = await load();
    expect(await getSettingsSafe()).toEqual({});
  });
});

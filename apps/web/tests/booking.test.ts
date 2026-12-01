import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, createBooking, getMonthAvailability, validateCoupon } from "@/lib/booking-api";
import { advanceFor, previewTotals } from "@/lib/pricing";

describe("price preview matches the server's integer-paise rules", () => {
  // These cases are the same numbers asserted in apps/api/tests/test_pricing.py
  it("rounds the advance up and caps it at the total", () => {
    expect(advanceFor(1001, 30)).toBe(301);
    expect(advanceFor(100, 100)).toBe(100);
    expect(advanceFor(0, 30)).toBe(0);
  });

  it("adds add-ons, applies the discount to the subtotal, then takes the advance", () => {
    const t = previewTotals({ base: 1_000_000, addons: [200_000], discount: 120_000, advancePercent: 30 });
    expect(t).toEqual({ subtotal: 1_200_000, discount: 120_000, total: 1_080_000, advance: 324_000 });
  });

  it("never discounts below zero and takes the full fee for classes", () => {
    expect(previewTotals({ base: 100_000, addons: [], discount: 5_000_000, advancePercent: 30 }).total).toBe(0);
    const c = previewTotals({ base: 250_000, addons: [], advancePercent: 100, fullPayment: true });
    expect(c.advance).toBe(c.total);
    expect(Number.isInteger(c.advance)).toBe(true);
  });
});

describe("booking API client", () => {
  afterEach(() => vi.unstubAllGlobals());
  const respond = (status: number, body: unknown) => vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(body), { status })));

  it("exposes the server's error code and message (e.g. slot just taken)", async () => {
    respond(409, { detail: { code: "slot_taken", message: "That date/time was just taken. Please pick another." } });
    const err = await createBooking({} as never).catch((e) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err).toMatchObject({ status: 409, code: "slot_taken", message: "That date/time was just taken. Please pick another." });
  });

  it("flattens validation errors and handles plain-string details", async () => {
    respond(422, { detail: [{ msg: "Enter a valid 10-digit Indian mobile number" }, { msg: "Field required" }] });
    await expect(createBooking({} as never)).rejects.toThrow("Enter a valid 10-digit Indian mobile number; Field required");
    respond(400, { detail: "Captcha verification failed" });
    await expect(createBooking({} as never)).rejects.toThrow("Captcha verification failed");
  });

  it("gives friendly messages for rate limits and network failure", async () => {
    respond(429, {});
    await expect(validateCoupon({ code: "X" })).rejects.toThrow(/Too many attempts/);
    vi.stubGlobal("fetch", vi.fn(async () => { throw new TypeError("failed"); }));
    await expect(getMonthAvailability("id", "2026-12")).rejects.toThrow(/Can't reach the server/);
  });

  it("sends JSON to the right endpoint", async () => {
    const fetchMock = vi.fn(async () => new Response(JSON.stringify({ month: "2026-12", days: {} }), { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);
    await getMonthAvailability("abc", "2026-12");
    expect((fetchMock.mock.calls[0] as unknown as [string])[0]).toMatch(/\/availability\?service_id=abc&month=2026-12$/);
  });
});

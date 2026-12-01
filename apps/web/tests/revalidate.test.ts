import { beforeEach, describe, expect, it, vi } from "vitest";

const revalidateTag = vi.fn();
vi.mock("next/cache", () => ({ revalidateTag }));

const { POST } = await import("@/app/api/revalidate/route");

function req(body: unknown, secret?: string, raw = false) {
  return new Request("http://web.test/api/revalidate", {
    method: "POST",
    headers: { "content-type": "application/json", ...(secret ? { "x-revalidate-secret": secret } : {}) },
    body: raw ? (body as string) : JSON.stringify(body),
  });
}

describe("POST /api/revalidate", () => {
  beforeEach(() => {
    revalidateTag.mockClear();
    process.env.REVALIDATE_SECRET = "s3cret-value";
  });

  it("is disabled (503) when no secret is configured", async () => {
    delete process.env.REVALIDATE_SECRET;
    const res = await POST(req({ tags: ["services"] }, "anything"));
    expect(res.status).toBe(503);
    expect(revalidateTag).not.toHaveBeenCalled();
  });

  it("rejects missing and wrong secrets without revalidating", async () => {
    expect((await POST(req({ tags: ["services"] }))).status).toBe(401);
    expect((await POST(req({ tags: ["services"] }, "wrong-secret!"))).status).toBe(401);
    expect((await POST(req({ tags: ["services"] }, "s3cret-valu"))).status).toBe(401); // length differs
    expect(revalidateTag).not.toHaveBeenCalled();
  });

  it("revalidates each known tag once", async () => {
    const res = await POST(req({ tags: ["services", "instagram", "services"] }, "s3cret-value"));
    expect(res.status).toBe(200);
    expect((await res.json()).revalidated).toEqual(["services", "instagram"]);
    expect(revalidateTag.mock.calls.map((c) => c[0])).toEqual(["services", "instagram"]);
  });

  it("rejects the whole request if any tag is unknown", async () => {
    const res = await POST(req({ tags: ["services", "everything"] }, "s3cret-value"));
    expect(res.status).toBe(400);
    expect(revalidateTag).not.toHaveBeenCalled();
  });

  it.each([[{}], [{ tags: [] }], [{ tags: "services" }], [{ tags: [1] }]])("rejects bad body %j", async (body) => {
    expect((await POST(req(body, "s3cret-value"))).status).toBe(400);
  });

  it("rejects invalid JSON", async () => {
    expect((await POST(req("{not json", "s3cret-value", true))).status).toBe(400);
  });
});

import { timingSafeEqual } from "node:crypto";
import { revalidateTag } from "next/cache";
import { NextResponse } from "next/server";
import { TAGS, type Tag } from "@/lib/api";

/**
 * On-demand ISR revalidation (spec 5.1). The FastAPI backend calls this after admin changes:
 *   POST /api/revalidate   header x-revalidate-secret: <REVALIDATE_SECRET>   body {"tags": ["services"]}
 * Unknown tags reject the whole request. Time-based ISR (5 min) is the fallback if a call is missed.
 */
function secretMatches(provided: string | null, expected: string): boolean {
  if (!provided) return false;
  const a = Buffer.from(provided);
  const b = Buffer.from(expected);
  return a.length === b.length && timingSafeEqual(a, b);
}

export async function POST(request: Request) {
  const expected = process.env.REVALIDATE_SECRET;
  if (!expected) {
    return NextResponse.json({ error: "Revalidation is not configured" }, { status: 503 });
  }
  if (!secretMatches(request.headers.get("x-revalidate-secret"), expected)) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return NextResponse.json({ error: "Invalid JSON" }, { status: 400 });
  }
  const tags = (body as { tags?: unknown })?.tags;
  if (!Array.isArray(tags) || tags.length === 0 || tags.length > TAGS.length) {
    return NextResponse.json({ error: "Provide a non-empty tags array" }, { status: 400 });
  }
  const unknown = tags.filter((t) => typeof t !== "string" || !(TAGS as readonly string[]).includes(t));
  if (unknown.length) {
    return NextResponse.json({ error: "Unknown tag(s)", unknown }, { status: 400 });
  }

  const unique = [...new Set(tags as Tag[])];
  for (const tag of unique) revalidateTag(tag);
  return NextResponse.json({ revalidated: unique, at: new Date().toISOString() });
}

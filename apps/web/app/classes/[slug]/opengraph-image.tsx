import { getClass } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { OG_SIZE, OG_TYPE, ogImage } from "@/lib/og";

export const alt = "Saree class at Divi's Glow Studio";
export const size = OG_SIZE;
export const contentType = OG_TYPE;
export const revalidate = 3600;

export default async function Image({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const r = await getClass(slug);
  const c = r.state === "ok" ? r.data : null;
  const next = c?.batches[0];
  return ogImage({
    eyebrow: "Class",
    title: c?.name ?? "Saree class",
    subtitle: next ? `Next batch: ${formatDate(next.starts_at)}` : (c?.summary ?? undefined),
  });
}

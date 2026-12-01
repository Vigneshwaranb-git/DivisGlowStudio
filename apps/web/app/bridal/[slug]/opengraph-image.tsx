import { getService } from "@/lib/api";
import { OG_SIZE, OG_TYPE, ogImage } from "@/lib/og";
import { priceFrom } from "@/lib/format";

export const alt = "Bridal makeup package";
export const size = OG_SIZE;
export const contentType = OG_TYPE;
export const revalidate = 3600;

export default async function Image({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const r = await getService(slug);
  const s = r.state === "ok" ? r.data : null;
  return ogImage({
    eyebrow: "Bridal package",
    title: s?.name ?? "Bridal makeup",
    subtitle: s ? (priceFrom(s.base_price_paise, s.price_label ?? "From") ?? s.short_desc ?? undefined) : undefined,
  });
}

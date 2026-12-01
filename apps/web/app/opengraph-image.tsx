import { OG_SIZE, OG_TYPE, ogImage } from "@/lib/og";
import { site } from "@/lib/site";

export const alt = "Divi's Glow Studio: bridal makeup and saree artistry in Salem";
export const size = OG_SIZE;
export const contentType = OG_TYPE;

export default function Image() {
  return ogImage({ title: "Bridal makeup & saree artistry in Salem", subtitle: site.tagline });
}

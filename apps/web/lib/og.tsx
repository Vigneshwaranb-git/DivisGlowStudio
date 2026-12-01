import { ImageResponse } from "next/og";
import { site } from "./site";

export const OG_SIZE = { width: 1200, height: 630 };
export const OG_TYPE = "image/png";

// next/og renders without our webfonts; colours match the brand tokens in globals.css.
const PLUM = "#4A1C3B";
const PLUM_DARK = "#2E1126";
const GOLD = "#C9A35B";
const GOLD_LIGHT = "#E6CF9F";
const IVORY = "#FBF7F2";

/** Brand-templated share image (1200x630). Title is clipped so long names never overflow. */
export function ogImage({ title, eyebrow, subtitle }: { title: string; eyebrow?: string; subtitle?: string }) {
  const size = title.length > 48 ? 56 : title.length > 28 ? 68 : 84;
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          padding: 72,
          background: `linear-gradient(135deg, ${PLUM} 0%, ${PLUM_DARK} 100%)`,
          color: IVORY,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 16, color: GOLD_LIGHT, fontSize: 30 }}>
          <div style={{ width: 56, height: 2, background: GOLD }} />
          {eyebrow ?? site.city}
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
          <div style={{ fontSize: size, lineHeight: 1.1, fontWeight: 700, maxWidth: 1000 }}>{title.slice(0, 90)}</div>
          {subtitle && <div style={{ fontSize: 32, color: GOLD_LIGHT, maxWidth: 900 }}>{subtitle.slice(0, 120)}</div>}
        </div>
        <div style={{ display: "flex", justifyContent: "space-between", fontSize: 30, color: GOLD }}>
          <span>{site.name}</span>
          <span>{site.url.replace(/^https?:\/\//, "")}</span>
        </div>
      </div>
    ),
    { ...OG_SIZE },
  );
}

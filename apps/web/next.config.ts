import type { NextConfig } from "next";

const securityHeaders = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
  { key: "Strict-Transport-Security", value: "max-age=31536000; includeSubDomains" },
];

// Media is served from our own CDN/bucket (Cloudflare R2). next/image optimises it to AVIF/WebP.
// Set MEDIA_CDN_URL (e.g. https://media.example.com) at build time to allow that host.
function cdnPatterns(): NonNullable<NextConfig["images"]>["remotePatterns"] {
  const raw = process.env.MEDIA_CDN_URL;
  if (!raw) return [];
  try {
    const u = new URL(raw);
    return [{ protocol: u.protocol.replace(":", "") as "http" | "https", hostname: u.hostname, port: u.port }];
  } catch {
    throw new Error(`MEDIA_CDN_URL is not a valid URL: ${raw}`);
  }
}

const nextConfig: NextConfig = {
  distDir: process.env.NEXT_DIST_DIR || ".next",
  reactStrictMode: true,
  poweredByHeader: false,
  images: {
    formats: ["image/avif", "image/webp"],
    remotePatterns: cdnPatterns(),
    minimumCacheTTL: 60 * 60 * 24 * 30,
  },
  async headers() {
    return [{ source: "/(.*)", headers: securityHeaders }];
  },
};

export default nextConfig;

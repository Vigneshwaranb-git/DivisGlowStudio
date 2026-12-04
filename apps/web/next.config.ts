import type { NextConfig } from "next";

// Content-Security-Policy (spec section 12). Next.js needs inline scripts/styles; everything else is an allow-list:
// our API, the media CDN, Razorpay Checkout (script + iframe) and Cloudflare Turnstile.
function origin(raw: string | undefined): string {
  try {
    return raw ? new URL(raw).origin : "";
  } catch {
    return "";
  }
}
const isDev = process.env.NODE_ENV !== "production";
const apiOrigin = origin(process.env.NEXT_PUBLIC_API_URL);
const cdnOrigin = origin(process.env.MEDIA_CDN_URL);
// Object storage (R2/S3): admin uploads post to it and students stream private class videos from it
const storageOrigin = origin(process.env.NEXT_PUBLIC_STORAGE_ORIGIN);
const analytics = process.env.NEXT_PUBLIC_GA_MEASUREMENT_ID || process.env.NEXT_PUBLIC_META_PIXEL_ID;
const gaScript = " https://www.googletagmanager.com";
const metaScript = " https://connect.facebook.net";
const csp = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${isDev ? " 'unsafe-eval'" : ""} https://checkout.razorpay.com https://challenges.cloudflare.com${analytics ? gaScript + metaScript : ""}`,
  "style-src 'self' 'unsafe-inline'",
  `img-src 'self' data: blob: ${cdnOrigin} https://*.razorpay.com${analytics ? " https://www.google-analytics.com https://*.google-analytics.com https://www.googletagmanager.com https://www.facebook.com" : ""}`.trim(),
  `media-src 'self' blob: ${cdnOrigin} ${storageOrigin}`.trim(),
  "font-src 'self' data:",
  `connect-src 'self' ${apiOrigin} ${storageOrigin} https://*.razorpay.com https://challenges.cloudflare.com${analytics ? " https://www.google-analytics.com https://*.google-analytics.com https://*.analytics.google.com https://www.googletagmanager.com https://www.facebook.com https://connect.facebook.net" : ""}`.replace(/\s+/g, " "),
  "frame-src https://api.razorpay.com https://checkout.razorpay.com https://challenges.cloudflare.com",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");

const securityHeaders = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
  { key: "Content-Security-Policy", value: csp },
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
  // /bridal-makeup-<town> is served by app/areas/[slug]; the old internal path redirects to the pretty one
  async rewrites() {
    return [{ source: "/bridal-makeup-:slug", destination: "/areas/:slug" }];
  },
  async redirects() {
    return [{ source: "/areas/:slug", destination: "/bridal-makeup-:slug", permanent: true }];
  },
  async headers() {
    return [{ source: "/(.*)", headers: securityHeaders }];
  },
};

export default nextConfig;

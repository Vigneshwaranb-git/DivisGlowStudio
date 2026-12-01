/** NEXT_PUBLIC_APP_ENV is inlined at build time. Anything but "production" shows sample badges. */
export const isProduction = process.env.NEXT_PUBLIC_APP_ENV === "production";

export const API_BASE =
  process.env.API_INTERNAL_URL ?? process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";

export const isBuildPhase = process.env.NEXT_PHASE === "phase-production-build";

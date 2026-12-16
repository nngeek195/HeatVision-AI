import type { NextConfig } from "next";

/*
 * Security headers (Phase 6). The Content-Security-Policy allows only:
 *  - our own origin (pages, the MapLibre worker in public/maplibre, self-hosted fonts),
 *  - the HeatVision backend (NEXT_PUBLIC_API_BASE_URL, fixed at build time),
 *  - OpenFreeMap (basemap style, vector tiles, glyphs, sprites).
 * 'unsafe-inline' scripts are required by Next.js for statically prerendered pages without
 * nonces; 'unsafe-eval' is added only in development (React refresh / dev overlay).
 */
const isDev = process.env.NODE_ENV !== "production";
const apiOrigin = new URL(process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8010").origin;
const MAP_HOST = "https://tiles.openfreemap.org";

const CONTENT_SECURITY_POLICY = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${isDev ? " 'unsafe-eval'" : ""}`,
  "style-src 'self' 'unsafe-inline'",
  `img-src 'self' data: blob: ${MAP_HOST}`,
  "font-src 'self'",
  `connect-src 'self' ${apiOrigin} ${MAP_HOST}${isDev ? " ws:" : ""}`,
  "worker-src 'self' blob:",
  "child-src 'self' blob:",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");

const securityHeaders = [
  { key: "Content-Security-Policy", value: CONTENT_SECURITY_POLICY },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "X-Frame-Options", value: "DENY" },
  // Geolocation is used by "Use my location" on our own origin only.
  { key: "Permissions-Policy", value: "geolocation=(self), camera=(), microphone=(), payment=()" },
  ...(isDev ? [] : [{ key: "Strict-Transport-Security", value: "max-age=31536000; includeSubDomains" }]),
];

const nextConfig: NextConfig = {
  output: "standalone", // self-contained server for the Docker image (Phase 6)
  poweredByHeader: false,
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
};

export default nextConfig;

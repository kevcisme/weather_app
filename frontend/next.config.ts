import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // The container image needs a self-contained build; `next start` does not.
  output: process.env.BUILD_STANDALONE ? "standalone" : undefined,
  // No next/image here, so switch off its public /_next/image endpoint.
  images: { unoptimized: true },
  // The browser only talks to this server, which passes /api on to the API.
  async rewrites() {
    const api = process.env.API_INTERNAL_URL || "http://localhost:8000";
    return [{ source: "/api/:path*", destination: `${api}/:path*` }];
  },
};

export default nextConfig;

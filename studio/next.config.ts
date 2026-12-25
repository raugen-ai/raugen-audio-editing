import type { NextConfig } from "next";
import { PHASE_DEVELOPMENT_SERVER } from "next/constants";

export default function config(phase: string): NextConfig {
  const development = phase === PHASE_DEVELOPMENT_SERVER;
  return {
    output: development ? undefined : "export",
    reactStrictMode: true,
    trailingSlash: true,
    images: { unoptimized: true },
    ...(development
      ? {
          async rewrites() {
            return [{ source: "/api/:path*", destination: "http://127.0.0.1:8774/api/:path*" }];
          },
        }
      : {}),
  };
}

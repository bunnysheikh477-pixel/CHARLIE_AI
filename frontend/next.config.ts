import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // The UI is fully client-side, so it can be exported as static files and
  // served either by Vercel or directly by the FastAPI backend.
  output: "export",
  images: { unoptimized: true },
  outputFileTracingRoot: process.cwd(),
};

export default nextConfig;

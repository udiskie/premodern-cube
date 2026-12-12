import type { NextConfig } from "next";

// NEXT_PUBLIC_STATIC=1 builds the read-only static site for GitHub Pages into out/.
// Files named route.dev.ts need a server (local images, PDF builds, saving collections) and are left out of it.
const STATIC = process.env.NEXT_PUBLIC_STATIC === "1";

const config: NextConfig = {
  turbopack: { root: __dirname },
  pageExtensions: STATIC ? ["tsx", "ts"] : ["dev.ts", "tsx", "ts"],
  ...(STATIC && { output: "export", distDir: "out", basePath: process.env.NEXT_PUBLIC_BASE_PATH || undefined, trailingSlash: true }),
};
export default config;

import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Hide Next.js dev chrome (ISR/static indicator) — not part of BiteMind UI.
  devIndicators: {
    appIsrStatus: false,
    buildActivity: false,
  },
};

export default nextConfig;

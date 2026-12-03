import type { Config } from "tailwindcss";

export default {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        primary: {
          DEFAULT: "rgb(249 115 22 / <alpha-value>)",
          hover: "rgb(255 132 25 / <alpha-value>)",
          on: "rgb(28 10 0 / <alpha-value>)",
        },
        secondary: "rgb(255 183 131 / <alpha-value>)",
        accent: "rgb(255 183 131 / <alpha-value>)",
        background: "rgb(15 23 42 / <alpha-value>)",
        foreground: "rgb(248 250 252 / <alpha-value>)",
        surface: {
          DEFAULT: "rgb(25 28 34 / <alpha-value>)",
          dim: "rgb(15 23 42 / <alpha-value>)",
          high: "rgb(39 42 48 / <alpha-value>)",
          highest: "rgb(50 53 59 / <alpha-value>)",
          lowest: "rgb(12 14 18 / <alpha-value>)",
          container: "rgb(51 65 85 / <alpha-value>)",
        },
        ink: "rgb(248 250 252 / <alpha-value>)",
        muted: "rgb(148 163 184 / <alpha-value>)",
        outline: "rgb(100 116 139 / <alpha-value>)",
        border: {
          DEFAULT: "rgb(51 65 85 / <alpha-value>)",
          subtle: "rgb(30 41 59 / <alpha-value>)",
        },
        error: "rgb(239 68 68 / <alpha-value>)",
        success: "rgb(16 185 129 / <alpha-value>)",
        warn: "rgb(240 193 75 / <alpha-value>)",
        info: "rgb(109 182 255 / <alpha-value>)",
      },
      fontFamily: {
        display: ["var(--font-playfair)", "Georgia", "serif"],
        sans: ["var(--font-jakarta)", "system-ui", "sans-serif"],
      },
      boxShadow: {
        glow: "0 8px 24px var(--glow)",
        panel:
          "0 18px 42px rgba(0,0,0,0.32), inset 0 1px 0 rgba(255,255,255,0.03)",
      },
      keyframes: {
        pulseDot: {
          "0%, 100%": { opacity: "1", transform: "scale(1)" },
          "50%": { opacity: "0.45", transform: "scale(0.85)" },
        },
        fadeUp: {
          "0%": { opacity: "0", transform: "translateY(10px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
        shimmer: {
          "0%": { backgroundPosition: "200% 0" },
          "100%": { backgroundPosition: "-200% 0" },
        },
      },
      animation: {
        pulseDot: "pulseDot 1.6s ease-in-out infinite",
        fadeUp: "fadeUp 0.35s ease-out both",
        shimmer: "shimmer 1.8s linear infinite",
      },
    },
  },
  plugins: [],
} satisfies Config;

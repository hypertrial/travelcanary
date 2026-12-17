import type { NextConfig } from "next";
const config: NextConfig = {
  outputFileTracingIncludes: { "/*": ["./preview-data/aviation/v2/**/*"] },
  poweredByHeader: false,
  devIndicators: false,
  outputFileTracingExcludes: {
    "/*": [".travelcanary/**", ".tools/**", ".venv/**", "proofs/**"],
  },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "no-referrer" },
          {
            key: "Content-Security-Policy",
            value:
              "default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; connect-src 'self'",
          },
        ],
      },
    ];
  },
};
export default config;

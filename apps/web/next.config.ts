import path from "node:path";

import type { NextConfig } from "next";
import createNextIntlPlugin from "next-intl/plugin";

const withNextIntl = createNextIntlPlugin("./src/i18n/request.ts");

const securityHeaders = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Referrer-Policy", value: "same-origin" },
];

const nextConfig: NextConfig = {
  // Self-contained server bundle for the Docker image.
  output: "standalone",
  outputFileTracingRoot: path.join(import.meta.dirname, "../.."),
  transpilePackages: ["@crm/contracts"],
  poweredByHeader: false,
  experimental: {
    // D066 (owner's decision): a screen opened less than 15 seconds ago is shown
    // again from the browser's memory, without asking the server. The price,
    // accepted by the owner: for those seconds it may be out of date, and a
    // screen already opened stays visible after access was taken away.
    staleTimes: { dynamic: 15 },
  },
  reactStrictMode: true,
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
};

export default withNextIntl(nextConfig);

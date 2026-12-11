// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import path from "node:path";
import type { NextConfig } from "next";
import createNextIntlPlugin from "next-intl/plugin";

const withNextIntl = createNextIntlPlugin("./i18n/request.ts");

const nextConfig: NextConfig = {
  // This repo is edited by several agents and people; do not let `next dev` write AGENTS.md.
  agentRules: false,
  experimental: { agentUpgrade: false },
  // The static export lives in <repo>/data; trace from the repo root so the MCP and API route
  // handlers (which read it at request time) ship with it.
  outputFileTracingRoot: path.join(import.meta.dirname, "../../"),
  outputFileTracingIncludes: {
    "/**/*": ["../../data/export/**/*.json", "../../data/demo/export/**/*.json"],
    // Geist with Cyrillic for the share cards (lib/og-card.tsx): every route that draws one.
    "/[locale]/nahodka/**/*": ["./assets/og/*.ttf"],
    "/[locale]/akt/**/*": ["./assets/og/*.ttf"],
    "/[locale]/opengraph-image": ["./assets/og/*.ttf"],
    "/[locale]/twitter-image": ["./assets/og/*.ttf"],
  },
  transpilePackages: ["@murtvi/schema"],
  async headers() {
    return [
      {
        source: "/(.*)",
        headers: [
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Content-Security-Policy", value: "frame-ancestors 'none'" },
        ],
      },
      {
        source: "/api/:path*",
        headers: [{ key: "Access-Control-Allow-Origin", value: "*" }],
      },
    ];
  },
};

export default withNextIntl(nextConfig);

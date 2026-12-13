// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import path from "node:path";
import type { NextConfig } from "next";
import createNextIntlPlugin from "next-intl/plugin";

const withNextIntl = createNextIntlPlugin("./i18n/request.ts");

const nextConfig: NextConfig = {
  // The container image (Dockerfile) sets NEXT_OUTPUT=standalone; local builds keep the default.
  output: process.env.NEXT_OUTPUT === "standalone" ? "standalone" : undefined,
  // This repo is edited by several agents and people; do not let `next dev` write AGENTS.md.
  agentRules: false,
  experimental: { agentUpgrade: false },
  // The static export lives in <repo>/data; trace from the repo root so the MCP and API route
  // handlers (which read it at request time) ship with it.
  outputFileTracingRoot: path.join(import.meta.dirname, "../../"),
  outputFileTracingIncludes: {
    // Plus Geist with Cyrillic for the share cards (lib/og-card.tsx). Route keys are globs, so
    // a key like "/[locale]/…" is a character class and matches nothing: use the catch-all.
    "/**/*": ["../../data/export/**/*.json", "../../data/demo/export/**/*.json", "./assets/og/*.ttf"],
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

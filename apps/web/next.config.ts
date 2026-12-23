// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import path from "node:path";
import type { NextConfig } from "next";
import createNextIntlPlugin from "next-intl/plugin";
import { formerSlugRedirects, readFormerSlugs } from "./lib/former-slugs";

const withNextIntl = createNextIntlPlugin("./i18n/request.ts");

const nextConfig: NextConfig = {
  // The container image (Dockerfile) sets NEXT_OUTPUT=standalone; local builds keep the default.
  output: process.env.NEXT_OUTPUT === "standalone" ? "standalone" : undefined,
  // This repo is edited by several agents and people; do not let `next dev` write AGENTS.md.
  agentRules: false,
  // The page cache (docs/RENDERING.md „The page cache“): act and unit pages are rendered on their
  // first request and then served from memory until the next deploy. Memory only, bounded: the
  // LRU holds MURTVI_PAGE_CACHE_MB (default 160) of HTML and RSC, and nothing is written to disk,
  // where every day of every act and every unit would pile up. Build-time pages are still read
  // from the image.
  cacheMaxMemorySize: (Number(process.env.MURTVI_PAGE_CACHE_MB) || 160) * 2 ** 20,
  experimental: { agentUpgrade: false, isrFlushToDisk: false },
  // The static export lives in <repo>/data; trace from the repo root so the MCP and API route
  // handlers (which read it at request time) ship with it.
  outputFileTracingRoot: path.join(import.meta.dirname, "../../"),
  outputFileTracingIncludes: {
    // Plus Geist with Cyrillic for the share cards (lib/og-card.tsx). Route keys are globs, so
    // a key like "/[locale]/…" is a character class and matches nothing: use the catch-all.
    "/**/*": ["../../data/export/**/*.json", "../../data/demo/export/**/*.json", "./assets/og/*.ttf"],
  },
  transpilePackages: ["@murtvi/schema"],
  // PDF.js reads a lawyer's re-saved signed PDF (lib/lawyer-kep.ts); loaded from node_modules
  // at run time, only when such a PDF arrives.
  serverExternalPackages: ["pdfjs-dist"],
  // An act renamed since it was published keeps its old URLs: 308 to the slug it has now
  // (the export index's formerSlugs; lib/former-slugs.ts).
  async redirects() {
    const root = path.join(import.meta.dirname, "../../");
    const dir = process.env.MURTVI_DATA_DIR
      ? path.resolve(root, process.env.MURTVI_DATA_DIR)
      : path.join(root, "data", "export");
    return formerSlugRedirects(readFormerSlugs(dir));
  },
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

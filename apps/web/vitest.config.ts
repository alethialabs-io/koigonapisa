// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import path from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

const here = path.dirname(fileURLToPath(import.meta.url));

export default defineConfig({
  resolve: { alias: { "@": here } },
  // Opt out of PostCSS discovery: @tailwindcss/postcss is not a classic plugin and nothing here renders CSS.
  css: { postcss: {} },
  test: {
    environment: "node",
    include: ["./tests/**/*.test.ts"],
    css: false,
    server: { deps: { inline: [/@alethialabs\//] } },
  },
});

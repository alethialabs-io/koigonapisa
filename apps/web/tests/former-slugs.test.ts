// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { formerSlugRedirects, readFormerSlugs } from "@/lib/former-slugs";

describe("a renamed act keeps its old URLs (308)", () => {
  it("redirects the act, its markdown twin and every page under it", () => {
    const r = formerSlugRedirects({ ztr: "ztrryulnts" });
    expect(r).toEqual([
      { source: "/akt/ztr", destination: "/akt/ztrryulnts", permanent: true },
      { source: "/akt/ztr.md", destination: "/akt/ztrryulnts.md", permanent: true },
      { source: "/akt/ztr/:path*", destination: "/akt/ztrryulnts/:path*", permanent: true },
    ]);
  });
  it("skips what is not a slug, and a slug that stays", () => {
    expect(formerSlugRedirects({ "../x": "y", zn: "zn", "a b": "c" })).toEqual([]);
    expect(formerSlugRedirects(undefined)).toEqual([]);
  });
  it("reads the map from the export index, nothing when there is no export", () => {
    const dir = mkdtempSync(path.join(tmpdir(), "former-"));
    expect(readFormerSlugs(dir)).toBeUndefined();
    writeFileSync(path.join(dir, "index.json"), JSON.stringify({ formerSlugs: { zpkonpi: "zonpi" } }));
    expect(readFormerSlugs(dir)).toEqual({ zpkonpi: "zonpi" });
  });
});

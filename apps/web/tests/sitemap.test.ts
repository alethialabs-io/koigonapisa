// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { SITEMAP_PART, dedupe, sitemapIndexXml, sitemapPartXml, sitemapParts, sitemapPaths } from "@/lib/sitemap";

describe("sitemap", () => {
  const paths = ["/", ...Array.from({ length: SITEMAP_PART + 5 }, (_, i) => `/akt/x/chl-${i}`)];

  it("splits past the protocol's 50 000 URLs per file, every path in exactly one part", () => {
    expect(SITEMAP_PART).toBeLessThanOrEqual(50_000);
    expect(sitemapParts(paths.length)).toBe(2);
    expect(sitemapParts(0)).toBe(1);
    const urls = [0, 1].flatMap((i) => [...sitemapPartXml("https://k.bg", paths, i, "2026-12-21")!.matchAll(/<loc>([^<]*)<\/loc>/g)].map((m) => m[1]));
    expect(urls).toHaveLength(paths.length);
    expect(urls[0]).toBe("https://k.bg");
    expect(new Set(urls).size).toBe(paths.length);
    expect(sitemapPartXml("https://k.bg", paths, 2, "2026-12-21")).toBeUndefined();
  });

  it("lists every page once, though one ДВ issue may amend an act several times", () => {
    expect(dedupe(["/", "/akt/gpk/izmenenia/2023-11", "/akt/gpk/izmenenia/2023-11", "/akt/gpk"])).toEqual(["/", "/akt/gpk/izmenenia/2023-11", "/akt/gpk"]);
    const all = sitemapPaths();
    expect(all.length).toBeGreaterThan(0);
    expect(new Set(all).size).toBe(all.length);
  });

  it("indexes the parts", () => {
    const xml = sitemapIndexXml("https://k.bg", 2, "2026-12-21");
    expect(xml).toContain("<loc>https://k.bg/sitemap/0.xml</loc>");
    expect(xml).toContain("<loc>https://k.bg/sitemap/1.xml</loc>");
    expect(xml).not.toContain("sitemap/2.xml");
  });
});

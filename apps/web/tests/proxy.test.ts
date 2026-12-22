// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { cdnCacheable } from "@/lib/cdn-cache";
import { isLocaleImage } from "@/lib/locale-image";
import { englishRedirect } from "@/lib/single-locale";

describe("share-image paths pass the locale proxy as they are", () => {
  it("serves the image URLs Next emits, home included", () => {
    for (const p of ["/bg/opengraph-image", "/en/twitter-image", "/bg/akt/gpk/opengraph-image", "/en/nahodka/x--r1/twitter-image"]) {
      expect(isLocaleImage(p), p).toBe(true);
    }
  });
  it("leaves pages to next-intl", () => {
    for (const p of ["/bg", "/bg/akt/gpk", "/opengraph-image", "/akt/opengraph-image-x", "/de/opengraph-image"]) {
      expect(isLocaleImage(p), p).toBe(false);
    }
  });
});

describe("cdnCacheable", () => {
  it("covers act and unit pages and markdown twins, not act subpages", () => {
    expect(cdnCacheable("/akt/zdvp/chl-189z")).toBe(true);
    expect(cdnCacheable("/en/akt/gpk/chl-47/al-7")).toBe(true);
    expect(cdnCacheable("/akt/zpp.md")).toBe(true);
    expect(cdnCacheable("/akt/gpk/tekst")).toBe(false);
    expect(cdnCacheable("/akt/gpk/izmenenia/12225")).toBe(false);
    expect(cdnCacheable("/akt/gpk")).toBe(true);
    expect(cdnCacheable("/")).toBe(false);
  });
  it("covers the list pages, whose every filtered view changes only with a deploy", () => {
    for (const p of ["/aktove", "/komisii", "/pokritie"]) expect(cdnCacheable(p), p).toBe(true);
    expect(cdnCacheable("/vklyuchete-se")).toBe(false);
  });
});

describe("English URLs redirect to Bulgarian (#100)", () => {
  it("strips the /en prefix and leaves other paths alone", () => {
    expect(englishRedirect("/en")).toBe("/");
    expect(englishRedirect("/en/akt/gpk/chl-47")).toBe("/akt/gpk/chl-47");
    expect(englishRedirect("/en/akt/zpp.md")).toBe("/akt/zpp.md");
    expect(englishRedirect("/akt/gpk")).toBeNull();
    expect(englishRedirect("/enforcement")).toBeNull();
  });
});

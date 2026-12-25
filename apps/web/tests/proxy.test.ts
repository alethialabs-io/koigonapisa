// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { actDayRedirect, actDayRewrite } from "@/lib/act-day";
import { cdnCacheable } from "@/lib/cdn-cache";
import { isLocaleImage } from "@/lib/locale-image";
import { noindex, ROBOTS_DISALLOW_ALL } from "@/lib/noindex";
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

describe("an act on a chosen day is served by its cached day route", () => {
  const q = (s: string) => new URLSearchParams(s);
  it("rewrites ?den= (or ?day=) on an act page to /akt/{slug}/den/{day}", () => {
    expect(actDayRewrite("/akt/zsv", q("den=2015-01-01"))).toBe("/akt/zsv/den/2015-01-01");
    expect(actDayRewrite("/akt/zsv", q("day=2015-01-01"))).toBe("/akt/zsv/den/2015-01-01");
    expect(actDayRewrite("/akt/zsv", q("den=&day=2015-01-01"))).toBe("/akt/zsv/den/2015-01-01");
  });
  it("rewrites a provision on a day too", () => {
    expect(actDayRewrite("/akt/zsv/chl-201", q("den=2015-01-01"))).toBe("/akt/zsv/den/2015-01-01/chl-201");
    expect(actDayRewrite("/akt/gpk/chl-47/al-7", q("den=2015-01-01"))).toBe("/akt/gpk/den/2015-01-01/chl-47/al-7");
  });
  it("leaves the export's day, a non-date and other pages alone", () => {
    expect(actDayRewrite("/akt/zsv", q(""))).toBeNull();
    expect(actDayRewrite("/akt/zsv", q("den=2026-02-31"))).toBeNull();
    expect(actDayRewrite("/akt/zsv", q("den=../x"))).toBeNull();
    expect(actDayRewrite("/akt/zsv/tekst", q("den=2015-01-01"))).toBeNull();
    expect(actDayRewrite("/akt/zpp.md", q("den=2015-01-01"))).toBeNull();
    expect(actDayRewrite("/akt/zpp/chl-1.md", q("den=2015-01-01"))).toBeNull();
    expect(actDayRewrite("/akt/zsv/izmenenia/2020-5", q("den=2015-01-01"))).toBeNull();
    expect(actDayRewrite("/akt/zsv/opengraph-image", q("den=2015-01-01"))).toBeNull();
    expect(actDayRewrite("/akt/zsv/den/2015-01-01", q("den=2016-01-01"))).toBeNull();
    expect(actDayRewrite("/aktove", q("den=2015-01-01"))).toBeNull();
  });
  it("sends the day route, asked for directly, to the public URL", () => {
    expect(actDayRedirect("/akt/zsv/den/2015-01-01")).toBe("/akt/zsv?den=2015-01-01");
    expect(actDayRedirect("/akt/gpk/den/2015-01-01/chl-47/al-7")).toBe("/akt/gpk/chl-47/al-7?den=2015-01-01");
    expect(actDayRedirect("/akt/zsv/chl-201")).toBeNull();
    expect(actDayRedirect("/akt/zsv")).toBeNull();
  });
});

describe("staging is never indexed (SITE_NOINDEX)", () => {
  it("only SITE_NOINDEX=1 hides the server", () => {
    expect(noindex({ SITE_NOINDEX: "1" } as NodeJS.ProcessEnv)).toBe(true);
    for (const v of [undefined, "", "0", "true"]) expect(noindex({ SITE_NOINDEX: v } as NodeJS.ProcessEnv), String(v)).toBe(false);
  });
  it("disallows every path to every crawler", () => {
    expect(ROBOTS_DISALLOW_ALL).toBe("User-agent: *\nDisallow: /\n");
  });
});

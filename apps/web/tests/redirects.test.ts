// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { inSection } from "@/lib/nav";
import { removedPageRedirect } from "@/lib/redirects";

const go = (path: string, q = "") => removedPageRedirect(path, new URLSearchParams(q));

describe("/labirint is gone (#146): every old link lands on the page that answers it", () => {
  it("sends a start to its act, provision or finding", () => {
    expect(go("/labirint")).toBe("/aktove");
    expect(go("/labirint/")).toBe("/aktove");
    expect(go("/labirint", "from=zzd")).toBe("/akt/zzd");
    expect(go("/labirint", "from=zdsl/chl-84a/al-4")).toBe("/akt/zdsl/chl-84a/al-4");
    expect(go("/labirint", "from=zdsl%2Fchl-84a%2Fal-4")).toBe("/akt/zdsl/chl-84a/al-4");
    expect(go("/labirint", "from=zki-chl-13a-al-2--r1")).toBe("/nahodka/zki-chl-13a-al-2--r1");
  });
  it("keeps the day, drops what is not a start", () => {
    expect(go("/labirint", "from=zzd&den=2020-01-01")).toBe("/akt/zzd?den=2020-01-01");
    expect(go("/labirint", "from=zzd&day=2020-01-01")).toBe("/akt/zzd?den=2020-01-01");
    expect(go("/labirint", "from=zzd&den=bad")).toBe("/akt/zzd");
    expect(go("/labirint", "from=<script>")).toBe("/aktove");
    expect(go("/labirint", "from=//evil.example")).toBe("/aktove");
  });
  it("sends pages merged in the redo to the page that took them in", () => {
    expect(go("/prinos")).toBe("/vklyuchete-se#zadachi");
    expect(go("/prinos/")).toBe("/vklyuchete-se#zadachi");
    expect(go("/za-ai")).toBe("/danni#ai");
  });
  it("leaves other paths alone", () => {
    expect(go("/aktove")).toBeNull();
    expect(go("/labirinth")).toBeNull();
  });
});

describe("navigation marks the current section", () => {
  const acts = { href: "/aktove", also: ["/akt", "/komisii"] };
  it("by the path and the paths that belong to it", () => {
    expect(inSection("/aktove", acts)).toBe(true);
    expect(inSection("/akt/zzd/chl-45", acts)).toBe(true);
    expect(inSection("/komisii", acts)).toBe(true);
    expect(inSection("/aktovete", acts)).toBe(false);
    expect(inSection("/", acts)).toBe(false);
  });
});

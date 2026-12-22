// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { pageMeta } from "@/lib/meta";
import { PLACES, places } from "@/lib/nav";

describe("every page shares its own card (docs/DESIGN.md „Shareability“)", () => {
  it("sets og: and twitter: from the page, in Bulgarian", () => {
    const m = pageMeta({ title: "Актове", description: "Всички актове.", path: "/aktove" });
    expect(m.openGraph).toMatchObject({ title: "Актове · koigonapisa.bg", description: "Всички актове.", url: "/aktove", locale: "bg_BG" });
    expect(m.twitter).toMatchObject({ card: "summary_large_image", title: "Актове · koigonapisa.bg", description: "Всички актове." });
    expect(m.alternates?.canonical).toBe("/aktove");
  });
});

describe("navigation", () => {
  it("keeps the lawyer-verification slot hidden until its lane enables it", () => {
    expect(PLACES.some((p) => p.key === "verify")).toBe(true);
    expect(places().some((p) => p.key === "verify")).toBe(false);
    expect(places((p) => Boolean(p.primary)).map((p) => p.href)).toEqual(["/aktove", "/komisii", "/pokritie", "/proveri", "/metodologia", "/danni"]);
  });
});

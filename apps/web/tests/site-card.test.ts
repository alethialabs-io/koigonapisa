// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { getIndex } from "@/lib/data";
import { actCardContent, deadRefs, homeCardContent } from "@/lib/og-card";

describe("site cards", () => {
  it("home card counts kernel-checked findings (proven + probable) and acts", () => {
    const t = getIndex().totals;
    const bg = homeCardContent("bg");
    expect(bg.title.startsWith(deadRefs(t.proven + t.probable, "bg"))).toBe(true);
    expect(bg.title).toContain(`${t.acts} акт`);
    expect(homeCardContent("en").title).toContain("dead reference");
  });

  it("every act has a card in both languages; unknown acts have none", () => {
    for (const a of getIndex().acts) {
      const c = actCardContent(a.slug, "bg")!;
      expect(c.eyebrow).toBe(a.curation === "automatic" ? `${a.short} · автоматично` : a.short);
      expect(c.text).not.toContain("здраве");
      expect(c.text).toContain("препратки");
      expect(actCardContent(a.slug, "en")!.path).toBe(`/akt/${a.slug}`);
    }
    expect(actCardContent("no-such-act", "bg")).toBeUndefined();
  });

  it("Bulgarian plural", () => {
    expect(deadRefs(1, "bg")).toBe("1 неработеща препратка");
    expect(deadRefs(25, "bg")).toBe("25 неработещи препратки");
    expect(deadRefs(1, "en")).toBe("1 dead reference");
  });
});

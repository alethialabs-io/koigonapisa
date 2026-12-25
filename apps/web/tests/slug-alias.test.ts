// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { slugAlias } from "@/lib/slug-alias";

describe("old unit URLs (#108)", () => {
  const slugs = new Set(["chl-166", "chl-166_1", "chl-166_1/al-2", "chl-143ya4", "dr/par-1", "dr/par-1/t-3", "chl-1661"]);
  it("maps the web's former forms to the served slug", () => {
    expect(slugAlias(slugs, "par-1-dr/t-3")).toBe("dr/par-1/t-3");
    expect(slugAlias(slugs, "chl-143ya-4")).toBe("chl-143ya4");
  });
  it("maps a flattened superscript from before #94", () => {
    expect(slugAlias(new Set(["chl-166_1/al-2"]), "chl-1661/al-2")).toBe("chl-166_1/al-2");
  });
  it("leaves served, unknown and ambiguous slugs alone", () => {
    expect(slugAlias(slugs, "chl-166_1")).toBeUndefined();
    expect(slugAlias(slugs, "chl-999")).toBeUndefined();
    expect(slugAlias(new Set(["chl-11_1", "chl-1_11"]), "chl-111")).toBeUndefined();
  });
});

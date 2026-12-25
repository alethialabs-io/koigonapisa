// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { COMMITTEES, committeeLabel, loadCommittees } from "@/lib/committees";
import { committeeLists } from "@/lib/committee-list";
import { committeeOptions } from "@/lib/list-query";

describe("committees of the current National Assembly (#192)", () => {
  it("3621 is the 51st assembly's, marked as such, not the current assembly's", () => {
    const c = COMMITTEES.committees["3621"];
    if (!c) return; // the registry no longer names it
    expect(COMMITTEES.assembly).toBe("52-ро Народно събрание");
    expect(c.current).toBe(false);
    expect(c.assembly).toBe("51-во Народно събрание");
    expect(committeeLabel(c)).toBe(`${c.name} (51-во НС)`);
    expect(committeeLists([]).find((l) => l.id === "3621")).toMatchObject({ current: false, name: `${c.name} (51-во НС)` });
    expect(committeeOptions(Object.keys(COMMITTEES.acts)).find((o) => o.id === "3621")?.name).toContain("(51-во НС)");
  });

  it("the 52nd assembly's committees are current and unmarked", () => {
    for (const id of ["3816", "3793", "3803"]) {
      const c = COMMITTEES.committees[id];
      if (!c) continue;
      expect(c.current).toBe(true);
      expect(committeeLabel(c)).toBe(c.name);
    }
  });

  it("a committee's own assembly in the registry wins over the default", () => {
    const r = loadCommittees({
      assembly: "52-ро Народно събрание",
      committees: { "1": { name: "А", url: "u" }, "2": { name: "Б", url: "u", assembly: "50-то Народно събрание" }, "3621": { name: "В", url: "u", assembly: "52-ро Народно събрание" } },
      acts: {},
    });
    expect(r.committees["1"]).toMatchObject({ current: true, assembly: "52-ро Народно събрание" });
    expect(r.committees["2"]).toMatchObject({ current: false, assembly: "50-то Народно събрание" });
    expect(r.committees["3621"]).toMatchObject({ current: true });
  });
});

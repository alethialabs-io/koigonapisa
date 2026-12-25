// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { existsSync, readdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { checkUnit } from "@/lib/legal/check";
import { kernelVerdictAt, type KernelTimelineFile } from "@/lib/legal/kernel-timeline";
import { getAct, resolveDataDir } from "@/lib/data";

const dir = path.join(resolveDataDir(), "timelines");
const files = existsSync(dir) ? readdirSync(dir).filter((f) => f.endsWith(".json")) : [];

describe("kernel timelines", () => {
  it("lookup takes the last entry not after the day", () => {
    const u = { unit: "x", theorem: "T", timeline: [["1879-01-01", "defect:absent"], ["2020-01-01", "ok"], ["2024-05-01", "defect:repealed"]] as [string, string][] };
    expect(kernelVerdictAt(u, "2019-12-31")).toBe("absent");
    expect(kernelVerdictAt(u, "2020-01-01")).toBe("ok");
    expect(kernelVerdictAt(u, "2030-01-01")).toBe("repealed");
  });

  // The site's checker must agree with the kernel on every unit, on every breakpoint and the
  // day before it. A disagreement is a bug in one of them.
  it.runIf(files.length > 0)("site checker agrees with the kernel on every unit and breakpoint", () => {
    let n = 0;
    const bad: string[] = [];
    for (const f of files) {
      const tl = JSON.parse(readFileSync(path.join(dir, f), "utf8")) as KernelTimelineFile;
      const act = getAct(tl.act)!;
      const units = new Map(act.units.map((u) => [u.slug, u]));
      for (const u of tl.units) {
        const unit = units.get(u.unit)!;
        for (const [day] of u.timeline) {
          for (const d of [day, prev(day)]) {
            if (d < "1879-01-01") continue;
            const k = kernelVerdictAt(u, d);
            const site = checkUnit(act, unit.path, d).verdict;
            n++;
            if (k !== site && bad.length < 10) bad.push(`${tl.act}/${u.unit} @ ${d}: kernel ${k}, site ${site}`);
          }
        }
      }
    }
    expect(bad).toEqual([]);
    expect(n).toBeGreaterThan(0);
    // every unit of every act, every breakpoint: ~4 s on a laptop, ~6 s on a 2-core CI runner
  }, 900_000); // every act of the batch (docs/SCALE.md)
});

function prev(day: string): string {
  const t = new Date(`${day}T00:00:00Z`);
  t.setUTCDate(t.getUTCDate() - 1);
  return t.toISOString().slice(0, 10);
}

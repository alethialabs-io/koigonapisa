// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { actSlugs, getAct } from "@/lib/data";
import { versionAt } from "@/lib/legal/timeline";
import { effectiveDays, slimAct } from "@/lib/slim";

describe("slim act for the front page", () => {
  for (const slug of actSlugs()) {
    it(`${slug}: same article statuses and timeline days, a fraction of the bytes`, () => {
      const act = getAct(slug)!;
      const slim = slimAct(act);
      const full = new Map(act.units.map((u) => [u.slug, u]));
      const days = [...new Set(act.units.flatMap((u) => u.versions.map((v) => v.span.from)))].sort();
      for (const u of slim.units) {
        const f = full.get(u.slug)!;
        for (const day of days.filter((_, i) => i % 7 === 0)) {
          expect(versionAt(u, day)?.status, `${u.slug} ${day}`).toBe(versionAt(f, day)?.status);
          expect(Boolean(versionAt(u, day)?.text)).toBe(Boolean(versionAt(f, day)?.text));
        }
      }
      // the old per-issue computation, over every unit
      const eff = effectiveDays(act);
      for (const e of act.timeline) {
        const old = act.units
          .flatMap((u) => u.versions)
          .filter((v) => v.cause.dv?.year === e.dv.year && v.cause.dv.number === e.dv.number && v.span.from >= e.dv.date)
          .map((v) => v.span.from)
          .sort()[0];
        expect(eff[`${e.dv.year}-${e.dv.number}`]).toBe(old);
      }
      // at most a third of the bytes for any act over 200 KB, beside its findings and the references they
      // cite, which the slim form carries whole (ППЗПП (2019): 44 findings „Вероятно“ after AI review round
      // 11); a small act's slim form carries its timeline and findings whole and can be as large as the act,
      // which costs nothing at that size
      const fullBytes = JSON.stringify(act).length;
      const whole = JSON.stringify(slim.findings).length + JSON.stringify(slim.references).length;
      if (fullBytes > 200_000) expect(JSON.stringify(slim).length - whole).toBeLessThan(fullBytes / 3);
    });
  }
});

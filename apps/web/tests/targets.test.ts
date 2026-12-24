// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/** targetsFor sends only span and status; every finding must read the same on every day. */

import { describe, expect, it } from "vitest";
import { actSlugs, getAct, getIndex } from "@/lib/data";
import { findingActiveAt } from "@/lib/legal/timeline";
import { targetsFor } from "@/lib/view";

describe("slim targets", () => {
  for (const slug of actSlugs()) {
    it(`${slug}: every finding holds on the same days as with full units`, () => {
      const act = getAct(slug)!;
      const targets = targetsFor(act.findings);
      const refs = new Map(act.references.map((r) => [r.id, r]));
      for (const f of act.findings) {
        const t = getAct(f.tgt.act);
        const full = t?.units.find((u) => u.slug === f.tgt.slug);
        const slim = targets[`${f.tgt.act}/${f.tgt.slug}`];
        if (!full) continue;
        expect(slim, f.id).toBeDefined();
        for (const v of slim!.versions) expect(Object.keys(v).sort()).toEqual(["span", "status"]);
        const days = new Set<string>([getIndex().asOf]);
        for (const v of full.versions) {
          days.add(v.span.from);
          if (v.span.to) days.add(v.span.to);
        }
        if (f.brokenSince) days.add(f.brokenSince.date);
        for (const d of days) {
          expect(findingActiveAt(f, refs.get(f.reference), slim, d), `${f.id} on ${d}`).toBe(
            findingActiveAt(f, refs.get(f.reference), full, d),
          );
        }
      }
    });
  }
});

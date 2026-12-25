// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { coveredRow, FINE_QUEUE, heldBackRows, notBuilt } from "@/lib/coverage";
import { demoDataset } from "./helpers";

const ds = demoDataset();

describe("coverage", () => {
  it("an act rebuilt from ДВ names its promulgation; a seeded one names its publisher and last issue", () => {
    const s = ds.index.acts[0]!;
    const dv = coveredRow(s, { act: s.slug, asOf: "2026-01-01", complete: { through: "2025-12-01" }, steps: 3 });
    expect(dv).toMatchObject({ source: "dv", completeThrough: "2025-12-01", steps: 3 });
    const seeded = coveredRow(s, { act: s.slug, asOf: "2026-01-01", seed: { publisher: "НАП", through: { year: 2020, number: 105 }, original: "https://nra.bg/x" }, steps: 0 });
    expect(seeded).toMatchObject({ source: "seed", seed: { publisher: "НАП", through: { year: 2020, number: 105 }, url: "https://nra.bg/x" }, steps: 0 });
  });

  it("held-back laws: the share of amendments not applied, or why the text did not build; laws never built only counted", () => {
    const held = [
      { slug: "zdkisdpki", short: "ЗДКИСДПКИ", title: "Закон за дейността на колективните инвестиционни схеми", reason: "failed-steps" as const, steps: 560, failedSteps: 312 },
      { slug: "zm", short: "ЗМ", title: "Закон за меридиана", reason: "build-error" as const, detail: "2 units under a § outside any zone (ДР, ПР, ЗР, ПЗР, ПДР)" },
      { short: "ЗС", title: "Закон за собствеността", reason: "no-html-base" as const },
      { short: "ЗХ", title: "Закон за х", reason: "no-base" as const },
    ];
    const rows = heldBackRows(held);
    expect(rows.map((r) => [r.short, r.reason.bg])).toEqual([
      ["ЗДКИСДПКИ", "неприложени изменения: 55,7 %"],
      ["ЗМ", "параграфи извън ДР, ПР и ЗР"],
    ]);
    expect(notBuilt(held)).toEqual({ beforeHtml: 1, noBase: 1 });
    expect(heldBackRows(undefined)).toEqual([]);
  });

  it("held-back laws: superseded failures and AI-applied steps are named apart (docs/AI-STEPS.md)", () => {
    const [row] = heldBackRows([
      { slug: "zpk", short: "ЗПК", title: "Закон за потребителския кредит", reason: "failed-steps" as const, steps: 94, failedSteps: 11, supersededSteps: 2, aiSteps: 3 },
    ]);
    expect(row!.reason.bg).toBe("неприложени изменения: 11,7 % (още 2 заменени изцяло по-късно; 3 приложени с ИИ)");
    expect(row!.reason.en).toBe("amendments not applied: 11.7 % (2 more superseded later; 3 applied with AI)");
  });

  it("the fine queue has no duplicates", () => {
    const shorts = FINE_QUEUE.map((q) => q.title);
    expect(new Set(shorts).size).toBe(shorts.length);
  });
});

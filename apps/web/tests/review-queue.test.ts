// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Finding } from "@murtvi/schema";
import { describe, expect, it } from "vitest";
import { getAllFindings, getIndex } from "@/lib/data";
import { nextInQueue, queueActs, reviewQueue } from "@/lib/review-queue";

const f = (id: string, act: string, tier: string) => ({ id, act, tier }) as unknown as Finding;
const order = ["zsv", "sk", "kt"];

describe("review queue", () => {
  const all = [f("kt-1", "kt", "signal"), f("sk-2", "sk", "probable"), f("zsv-9", "zsv", "probable"), f("sk-1", "sk", "probable"), f("x", "sk", "proven")];

  it("puts „Вероятно“ before „За проверка“, then fewest opinions, then corpus order", () => {
    const q = reviewQueue(all, (id) => (id === "zsv-9" ? 1 : 0), order);
    expect(q.map((i) => i.finding.id)).toEqual(["sk-1", "sk-2", "zsv-9", "kt-1"]);
  });

  it("leaves out findings a lawyer has already confirmed", () => {
    expect(reviewQueue(all, () => 0, order).some((i) => i.finding.id === "x")).toBe(false);
  });

  it("narrows to one act and walks to the next item", () => {
    const q = reviewQueue(all, () => 0, order, "sk");
    expect(q.map((i) => i.finding.id)).toEqual(["sk-1", "sk-2"]);
    expect(nextInQueue(q, "sk-1")?.finding.id).toBe("sk-2");
    expect(nextInQueue(q, "sk-2")).toBeUndefined();
    expect(nextInQueue(q, "nope")?.finding.id).toBe("sk-1");
  });

  it("covers every open finding in the export", () => {
    const acts = getIndex().acts.map((a) => a.slug);
    const q = reviewQueue(getAllFindings(), () => 0, acts);
    const open = getAllFindings().filter((x) => x.tier === "probable" || x.tier === "signal");
    expect(q).toHaveLength(open.length);
    expect(queueActs(q, acts).reduce((n, a) => n + a.count, 0)).toBe(open.length);
  });
});

// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Finding, Unit } from "@murtvi/schema";
import { describe, expect, it } from "vitest";
import { excerptAround, groupProblems, problemView, shortLabel, unitWithLineage } from "@/lib/problem";

const seg = (n: number) => [{ t: "art" as const, n, s: 0, sup: 0 }];
const unit = (slug: string, label: string, versions: Unit["versions"], parent?: string): Unit => ({ slug, label, path: seg(1), versions, ...(parent ? { parent } : {}) });
const v = (from: string, text: string, lineage: number, extra: Partial<Unit["versions"][number]> = {}): Unit["versions"][number] => ({
  span: { from, ...(extra.span ?? {}) },
  status: "live",
  cause: { type: "enacted" },
  text,
  lineage,
  ...extra,
});

// ППЗПП (2019), чл. 37: ал. 3 moved to ал. 4 on 6.2.2023 (ДВ, бр. 11), a new ал. 3 took its place.
const units: Unit[] = [
  unit("chl-37/al-3", "чл. 37, ал. 3", [
    v("2020-05-05", "Процедура за управителни съвети.", 180, { span: { from: "2020-05-05", to: "2023-02-06" } }),
    v("2023-02-06", "Процедура за независими членове.", 430),
  ]),
  unit("chl-37/al-4", "чл. 37, ал. 4", [
    v("2020-05-05", "При провеждане на процедурите по ал. 1, 2 и 3 се спазват принципите.", 181, { span: { from: "2020-05-05", to: "2023-02-06" } }),
    v("2023-02-06", "Процедура за управителни съвети.", 180),
  ]),
  unit("chl-37/al-5", "чл. 37, ал. 5", [v("2023-02-06", "При провеждане на процедурите по ал. 1, 2 и 3 се спазват принципите.", 181)]),
  unit("chl-9", "чл. 9", [
    v("2020-05-05", "Старият текст.", 9, { span: { from: "2020-05-05", to: "2023-10-06" } }),
    { span: { from: "2023-10-06" }, status: "repealed", cause: { type: "repealed", dv: { year: 2023, number: 84, date: "2023-10-06" } }, lineage: 9 },
  ]),
];
const act = { units };
const ref = (label: string, slug: string) => ({ act: "ppzpp2019", path: seg(37), label: `${label} от ППЗПП (2019)`, slug });

describe("excerptAround", () => {
  it("keeps the words around the quote and marks the quote", () => {
    const e = excerptAround("При провеждане на процедурите по ал. 1, 2 и 3 се спазват принципите.", "по ал. 1, 2 и 3");
    expect(e).toEqual({ before: "При провеждане на процедурите ", match: "по ал. 1, 2 и 3", after: " се спазват принципите." });
  });

  it("cuts a long text at word boundaries with an ellipsis", () => {
    const words = Array.from({ length: 80 }, (_, i) => `дума${i}`).join(" ");
    const e = excerptAround(`${words} по чл. 5 ${words}`, "по чл. 5", 40);
    expect(e.match).toBe("по чл. 5");
    expect(e.before.startsWith("…")).toBe(true);
    expect(e.after.endsWith("…")).toBe(true);
    expect(e.before.length).toBeLessThanOrEqual(42);
    expect(e.before.slice(1)).toMatch(/^дума\d+ /);
  });

  it("falls back to the text's start when the quote is not in it", () => {
    expect(excerptAround("Кратък текст.", "чл. 99")).toEqual({ before: "Кратък текст.", match: "", after: "" });
  });
});

describe("unitWithLineage", () => {
  it("finds where a renumbered text sits on the day", () => {
    expect(unitWithLineage(units, 180, "2026-12-19")?.slug).toBe("chl-37/al-4");
    expect(unitWithLineage(units, 180, "2021-01-01")?.slug).toBe("chl-37/al-3");
    expect(unitWithLineage(units, 9, "2026-12-19")).toBeUndefined();
  });
});

describe("problemView", () => {
  it("misdirected: the citing words, the text there now, and where the meant text went", () => {
    const f = { src: ref("чл. 37, ал. 5", "chl-37/al-5"), tgt: ref("чл. 37, ал. 3", "chl-37/al-3"), kind: "misdirected" as const, asOf: "2026-12-19" };
    const p = problemView(f, { quote: "по ал. 1, 2 и 3", intended: 180 }, act, act);
    expect(p.citing.excerpt?.match).toBe("по ал. 1, 2 и 3");
    expect(p.citing.href).toBe("/akt/ppzpp2019/chl-37/al-5");
    expect(p.target).toMatchObject({ state: "live", text: "Процедура за независими членове." });
    expect(p.intended).toEqual({ label: "чл. 37, ал. 4 от ППЗПП (2019)", href: "/akt/ppzpp2019/chl-37/al-4", text: "Процедура за управителни съвети." });
  });

  it("repealed: the day it went, the ДВ issue and the last text it had", () => {
    const f = { src: ref("чл. 37, ал. 5", "chl-37/al-5"), tgt: ref("чл. 9", "chl-9"), kind: "repealed" as const, asOf: "2026-12-19" };
    const p = problemView(f, { quote: "по ал. 1, 2 и 3" }, act, act);
    expect(p.target).toMatchObject({ state: "repealed", since: "2023-10-06", text: "Старият текст." });
    expect(p.target.cause?.dv?.number).toBe(84);
    expect(p.intended).toBeUndefined();
  });

  it("never: no such provision, with a link to the nearest one that exists", () => {
    const f = { src: ref("чл. 37, ал. 5", "chl-37/al-5"), tgt: ref("чл. 9, ал. 7", "chl-9/al-7"), kind: "dangling" as const, asOf: "2026-12-19" };
    const p = problemView(f, undefined, act, act);
    expect(p.target).toEqual({ label: "чл. 9, ал. 7 от ППЗПП (2019)", state: "never", href: "/akt/ppzpp2019/chl-9" });
  });

  it("an act we do not hold leaves the target without text or link", () => {
    const f = { src: ref("чл. 37, ал. 5", "chl-37/al-5"), tgt: { ...ref("чл. 6", "chl-6"), act: "zonpi" }, kind: "repealed" as const, asOf: "2026-12-19" };
    expect(problemView(f, undefined, act, undefined).target).toEqual({ label: "чл. 6 от ППЗПП (2019)", state: "never" });
  });
});

describe("shortLabel", () => {
  it("drops the page's own act, keeps another", () => {
    expect(shortLabel("чл. 37, ал. 5 от ППЗПП (2019)", "ППЗПП (2019)")).toBe("чл. 37, ал. 5");
    expect(shortLabel("чл. 6, ал. 1, т. 1 от ЗОНПИ", "ППЗПП (2019)")).toBe("чл. 6, ал. 1, т. 1 от ЗОНПИ");
  });
});

describe("groupProblems", () => {
  const p = (id: string, src: string, tgt: string, kind: Finding["kind"] = "repealed", tgtAct = "zonpi") =>
    ({ id, src: ref(src, src), tgt: { ...ref(tgt, tgt), act: tgtAct }, kind, tier: "probable" }) as Pick<Finding, "id" | "src" | "tgt" | "kind" | "tier">;

  it("one row per citing provision, kind, tier and cited act, in order", () => {
    const g = groupProblems([p("a", "chl-55", "t1"), p("b", "chl-37", "al-3", "misdirected", "ppzpp2019"), p("c", "chl-55", "t2"), p("d", "chl-55", "t3")]);
    expect(g.map((x) => x.items.map((i) => i.id))).toEqual([["a", "c", "d"], ["b"]]);
    expect(g[0]!.first.id).toBe("a");
  });
});

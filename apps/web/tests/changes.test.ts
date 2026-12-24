// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { changesBetween, changesInIssue, issueCounts, issueKey, parseIssueKey, rangeOf } from "@/lib/legal/changes";
import { tokens, wordDiff } from "@/lib/legal/diff";
import { demoDataset } from "./helpers";

const ds = demoDataset();

describe("wordDiff", () => {
  it("marks the changed words and keeps the rest", () => {
    expect(wordDiff("срокът е 7 дни от връчването", "срокът е 14 дни от връчването")).toEqual([
      { op: "same", text: "срокът е " },
      { op: "del", text: "7 " },
      { op: "ins", text: "14 " },
      { op: "same", text: "дни от връчването" },
    ]);
  });

  it("joins back to both texts", () => {
    const a = "Съдът се произнася с решение в едномесечен срок.";
    const b = "Съдът се произнася с определение в тримесечен срок, считано от постъпването.";
    const d = wordDiff(a, b);
    expect(d.filter((r) => r.op !== "ins").map((r) => r.text).join("")).toBe(a);
    expect(d.filter((r) => r.op !== "del").map((r) => r.text).join("")).toBe(b);
  });

  it("handles insertion from nothing and deletion to nothing", () => {
    expect(wordDiff("", "нов текст")).toEqual([{ op: "ins", text: "нов текст" }]);
    expect(wordDiff("стар текст", "")).toEqual([{ op: "del", text: "стар текст" }]);
    expect(tokens("a  b")).toEqual(["a  ", "b"]);
  });
});

describe("changes per ДВ issue", () => {
  it("issue keys round-trip", () => {
    expect(parseIssueKey(issueKey({ year: 2022, number: 5 }))).toEqual({ year: 2022, number: 5 });
    expect(parseIssueKey("2022-x")).toBeNull();
  });

  it("every issue of every demo act lists the provisions its versions name", () => {
    for (const act of ds.acts) {
      for (const row of issueCounts(act)) {
        const c = changesInIssue(act, row.dv);
        expect(c?.changes.length).toBe(row.count);
        for (const ch of c?.changes ?? []) {
          const u = act.units.find((x) => x.slug === ch.unit.slug)!;
          expect(u.versions.some((v) => v.cause.dv?.year === row.dv.year && v.cause.dv.number === row.dv.number)).toBe(true);
          if (ch.kind === "amended") expect(ch.diff.some((r) => r.op !== "same")).toBe(true);
        }
      }
    }
  });

  it("a repeal is reported with the text it removed", () => {
    const zpp = ds.acts.find((a) => a.summary.slug === "zpp")!;
    const all = issueCounts(zpp).flatMap((r) => changesInIssue(zpp, r.dv)!.changes);
    const repeal = all.find((c) => c.kind === "repealed" && c.unit.slug === "chl-7");
    expect(repeal?.before).toBeTruthy();
  });

  it("an unknown issue gives null", () => {
    expect(changesInIssue(ds.acts[0]!, { year: 1901, number: 1 })).toBeNull();
  });
});

describe("changesBetween", () => {
  const dates = (act: (typeof ds.acts)[number]) => [...new Set(act.units.flatMap((u) => u.versions.map((v) => v.span.from)))].sort();

  it("is empty for the same day and matches the per-issue changes across one issue", () => {
    for (const act of ds.acts) {
      const ds_ = dates(act);
      expect(changesBetween(act, ds_.at(-1)!, ds_.at(-1)!)).toEqual([]);
      for (const e of act.timeline) {
        const issue = changesInIssue(act, e.dv)!;
        for (const c of issue.changes) {
          if (c.kind === "other") continue;
          const day = c.from;
          const prev = new Date(Date.parse(day) - 86400000).toISOString().slice(0, 10);
          const r = changesBetween(act, prev, day).find((x) => x.unit.slug === c.unit.slug);
          expect(r, `${act.summary.slug} ${c.unit.label} on ${day}`).toBeDefined();
          expect(r!.after).toBe(c.after);
          expect(r!.by.some((d) => d.year === e.dv.year && d.number === e.dv.number)).toBe(true);
        }
      }
    }
  });

  it("joins the diff back to the texts on both days", () => {
    for (const act of ds.acts) {
      const d = dates(act);
      for (const r of changesBetween(act, d[0]!, d.at(-1)!)) {
        expect(r.diff.filter((x) => x.op !== "ins").map((x) => x.text).join("")).toBe(r.before ?? "");
        expect(r.diff.filter((x) => x.op !== "del").map((x) => x.text).join("")).toBe(r.after ?? "");
      }
    }
  });
});

describe("rangeOf", () => {
  it("orders the days and defaults to the year before the data's date", () => {
    expect(rangeOf("2024-05-01", "2023-01-01", "2026-06-01")).toEqual(["2023-01-01", "2024-05-01"]);
    expect(rangeOf(undefined, undefined, "2026-06-01")).toEqual(["2025-06-01", "2026-06-01"]);
    expect(rangeOf("nonsense", "2026-02-01", "2026-06-01")).toEqual(["2025-02-01", "2026-02-01"]);
    expect(rangeOf(undefined, "2024-02-29", "2026-06-01")).toEqual(["2023-02-28", "2024-02-29"]);
  });
});

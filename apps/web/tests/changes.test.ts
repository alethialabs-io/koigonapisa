// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { changesInIssue, issueCounts, issueKey, parseIssueKey } from "@/lib/legal/changes";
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

// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { claimant, closesIssues, kindOf, reviewers, workItems, type GhIssue } from "@/lib/contribute";

const issue = (number: number, title: string, labels: string[], extra: Partial<GhIssue> = {}): GhIssue => ({
  number,
  title,
  html_url: `https://github.com/x/y/issues/${number}`,
  labels: labels.map((name) => ({ name })),
  comments: 0,
  ...extra,
});

describe("contribute page data", () => {
  it("classifies work and skips epics and pull requests", () => {
    expect(kindOf(issue(16, "Ingest & certify: НПК", ["area:pipeline"]))).toBe("act");
    expect(kindOf(issue(64, "Review: § 9", ["needs-lawyer", "p0"]))).toBe("review");
    expect(kindOf(issue(8, "[Epic] Corpus", ["epic", "area:pipeline"]))).toBeNull();
    expect(kindOf(issue(9, "x", ["good first issue"], { pull_request: {} }))).toBeNull();
    expect(kindOf(issue(84, "Spec", ["area:b2b"]))).toBeNull();
  });

  it("reads closing keywords and fresh claims", () => {
    expect(closesIssues("Closes #16, fixes #20 and resolves #20. See #3.")).toEqual([16, 20]);
    const now = new Date("2026-12-11T12:00:00Z");
    const c = (body: string, at: string, login: string) => ({ body, created_at: at, user: { login } });
    expect(claimant([c("/claim I'll take it", "2026-12-10T00:00:00Z", "ana")], now)).toBe("ana");
    expect(claimant([c("/claim", "2026-11-01T00:00:00Z", "ana")], now)).toBeNull();
    expect(claimant([c("please /claim", "2026-12-10T00:00:00Z", "ana")], now)).toBeNull();
  });

  it("an open pull request beats a claim, a claim beats free", () => {
    const items = workItems(
      [issue(16, "Ingest & certify: НПК", []), issue(20, "Ingest & certify: ЗДДС", []), issue(21, "Ingest & certify: ЗКПО", [])],
      [{ number: 120, html_url: "u", body: "Closes #16", user: { login: "b" } }],
      new Map([[20, "ana"]]),
    );
    expect(items.map((i) => i.status.kind)).toEqual(["review", "claimed", "free"]);
  });

  it("credits reviewers by the name they gave, counts anonymous ones", () => {
    const r = (who: string) => issue(1, "[Confirm] x", ["legal-review"], { body: `**Присъда / Verdict:** \`confirm\`\n**Рецензент / Reviewer:** ${who}\n` });
    expect(reviewers([r("Иван Петров, адвокат"), r("Иван Петров"), r("анонимен / anonymous")])).toEqual({
      named: [{ name: "Иван Петров", reviews: 2 }],
      anonymous: 1,
    });
  });

  it("leaves out reviews closed as not planned (tests, spam)", () => {
    const body = "**Рецензент / Reviewer:** Тест (поддръжка)\n";
    const test = issue(111, "[Confirm] x", ["legal-review"], { body, state: "closed", state_reason: "not_planned" });
    const real = issue(112, "[Confirm] x", ["legal-review"], { body, state: "closed", state_reason: "completed" });
    expect(reviewers([test]).named).toEqual([]);
    expect(reviewers([real]).named).toEqual([{ name: "Тест (поддръжка)", reviews: 1 }]);
  });
});

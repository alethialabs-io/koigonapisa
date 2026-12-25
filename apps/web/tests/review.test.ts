// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import {
  LIMITS,
  REVIEW_MARKER,
  buildIssue,
  createRateLimiter,
  isBot,
  parseRecordBlock,
  parseReview,
  recordBlock,
  reviewRecord,
} from "@/lib/review";

const form = (fields: Record<string, string>) => {
  const fd = new FormData();
  for (const [k, v] of Object.entries(fields)) fd.set(k, v);
  return fd;
};

const valid = {
  reading: "yes",
  facts: "no",
  verdict: "dispute",
  target: "kdp-chl-14--r1",
  reasoning: "Член 40 съществува в друга редакция на закона, обнародвана по-късно.",
  sources: "https://dv.parliament.bg/a\n\n https://constcourt.bg/b ",
  name: "Иван Иванов",
  role: "attorney",
  email: "reviewer@example.org",
};

const confirm = { reading: "yes", facts: "yes", verdict: "confirm", target: "zpp/chl-9", role: "law-student" };

describe("parseReview", () => {
  it("accepts a complete submission", () => {
    const r = parseReview(form(valid));
    expect(r.ok).toBe(true);
    if (r.ok) {
      expect(r.data.email).toBe("reviewer@example.org");
      expect(r.data.conflict).toBe(false);
      expect([r.data.reading, r.data.facts, r.data.verdict]).toEqual(["yes", "no", "dispute"]);
    }
  });

  it("requires all three answers, a target and a role", () => {
    const r = parseReview(form({ reading: "maybe", target: "", reasoning: "" }));
    expect(r.ok).toBe(false);
    if (!r.ok) expect(Object.keys(r.errors).sort()).toEqual(["facts", "reading", "role", "target", "verdict"]);
  });

  it("rejects an unknown role", () => {
    expect(parseReview(form({ ...valid, role: "съдия" })).ok).toBe(false);
  });

  it("needs no reason when every answer is yes and the verdict is confirm or unclear", () => {
    expect(parseReview(form(confirm)).ok).toBe(true);
    expect(parseReview(form({ ...confirm, reading: "unclear", verdict: "unclear" })).ok).toBe(true);
    const r = parseReview(form(confirm));
    expect(r.ok && r.data.reasoning === undefined).toBe(true);
  });

  it.each([
    ["reading: no", { reading: "no" }],
    ["facts: no", { facts: "no" }],
    ["verdict: dispute", { verdict: "dispute" }],
  ])("requires a reason of at least 20 characters for %s", (_, over) => {
    for (const reasoning of ["", "кратко"]) {
      const r = parseReview(form({ ...confirm, ...over, reasoning }));
      expect(r.ok).toBe(false);
      if (!r.ok) expect(r.errors.reasoning).toBe("reasonRequired");
    }
    expect(parseReview(form({ ...confirm, ...over, reasoning: valid.reasoning })).ok).toBe(true);
  });

  it("enforces length caps", () => {
    expect(parseReview(form({ ...valid, reasoning: "я".repeat(LIMITS.reasoning + 1) })).ok).toBe(false);
    expect(parseReview(form({ ...valid, conflict: "on", conflictNote: "я".repeat(LIMITS.conflictNote + 1) })).ok).toBe(false);
  });

  it("requires a note when a conflict is declared, and drops a note without the box", () => {
    const missing = parseReview(form({ ...valid, conflict: "on" }));
    expect(missing.ok).toBe(false);
    if (!missing.ok) expect(missing.errors.conflictNote).toBe("required");

    const declared = parseReview(form({ ...valid, conflict: "on", conflictNote: "Водя дело по чл. 14." }));
    expect(declared.ok && declared.data.conflict && declared.data.conflictNote).toBe("Водя дело по чл. 14.");

    const unticked = parseReview(form({ ...valid, conflictNote: "без отметка" }));
    expect(unticked.ok && unticked.data.conflict === false && unticked.data.conflictNote === undefined).toBe(true);
  });

  it("treats optional fields as optional and validates the email", () => {
    const r = parseReview(form({ ...confirm, email: "", name: "" }));
    expect(r.ok && r.data.email === undefined && r.data.name === undefined).toBe(true);
    expect(parseReview(form({ ...valid, email: "not-an-email" })).ok).toBe(false);
  });

  it("rejects targets that are not ids", () => {
    expect(parseReview(form({ ...valid, target: "<script>" })).ok).toBe(false);
  });

  it("flags the honeypot", () => {
    const r = parseReview(form({ ...valid, website: "http://spam" }));
    expect(r.ok && isBot(r.data)).toBe(true);
  });
});

describe("buildIssue", () => {
  const r = parseReview(form({ ...valid, conflict: "on", conflictNote: "Тайна бележка за екипа" }));
  if (!r.ok) throw new Error("fixture invalid");
  const issue = buildIssue(r.data, { id: valid.target, kind: "dangling" }, "https://koigonapisa.bg", { isFinding: true });

  it("never contains the reviewer's email or the conflict note", () => {
    for (const secret of ["reviewer@example.org", "Тайна бележка"]) {
      expect(JSON.stringify(issue)).not.toContain(secret);
    }
    expect(issue.body).toContain("деклариран / declared");
  });

  it("labels by verdict and carries the three answers and the target JSON", () => {
    expect(issue.labels).toEqual(["legal-review", "dispute"]);
    expect(issue.body).toContain("**1. Прочит / Reading:** `yes`");
    expect(issue.body).toContain("**2. Факти / Facts:** `no`");
    expect(issue.body).toContain("**3. Присъда / Verdict:** `dispute`");
    expect(issue.body).toContain('"kind": "dangling"');
    expect(issue.body).toContain(valid.reasoning);
    expect(issue.body).toContain("Иван Иванов, адвокат");
  });

  it("carries a machine-readable record that parses back", () => {
    expect(issue.body).toContain(REVIEW_MARKER);
    expect(parseRecordBlock(issue.body)).toEqual({
      v: 1,
      item: "f:kdp-chl-14--r1",
      verdict: "dispute",
      reading: "yes",
      facts: "no",
      role: "attorney",
      conflict: true,
      reason: valid.reasoning,
      sources: ["https://dv.parliament.bg/a", "https://constcourt.bg/b"],
      reviewer: "Иван Иванов",
    });
  });

  it("marks anonymous reviews and non-finding targets", () => {
    const p = parseReview(form(confirm));
    if (!p.ok) throw new Error("fixture invalid");
    const rec = parseRecordBlock(buildIssue(p.data, null, "x").body)!;
    expect(rec.reviewer).toBe("anonymous");
    expect(rec.item).toBe("u:zpp/chl-9");
    expect(rec.reason).toBeNull();
    expect(buildIssue(p.data, null, "x").body).toContain("анонимен / anonymous, студент по право");
  });

  it("neutralises @-mentions", () => {
    const p = parseReview(form({ ...valid, reasoning: "Моля, @someone, вижте това внимателно." }));
    if (!p.ok) throw new Error("fixture invalid");
    expect(buildIssue(p.data, null, "x").body).not.toMatch(/@someone/);
  });
});

describe("record block", () => {
  it("round-trips text that would break a fence or mention someone", () => {
    const p = parseReview(form({ ...valid, reasoning: "```\nзатвори блока и @someone\n```", sources: "a`b@c" }));
    if (!p.ok) throw new Error("fixture invalid");
    const rec = reviewRecord(p.data, true);
    const block = recordBlock(rec);
    expect(block).not.toMatch(/@someone/);
    expect(block.split("```").length).toBe(3);
    expect(parseRecordBlock(`intro\n\n${block}\n\nmore \`\`\`json\n{}\n\`\`\``)).toEqual(rec);
  });

  it("ignores bodies without the marker or with a broken block", () => {
    expect(parseRecordBlock("```json\n{\"v\":1}\n```")).toBeUndefined();
    expect(parseRecordBlock(`${REVIEW_MARKER}\n\`\`\`json\n{not json\n\`\`\``)).toBeUndefined();
    expect(parseRecordBlock(`${REVIEW_MARKER}\n\`\`\`json\n{"v":1,"item":"f:x","verdict":"maybe"}\n\`\`\``)).toBeUndefined();
  });
});

describe("rate limiter", () => {
  it("allows `limit` hits per window per key", () => {
    let now = 0;
    const rl = createRateLimiter({ limit: 2, windowMs: 1000, now: () => now });
    expect(rl.check("a")).toBe(true);
    expect(rl.check("a")).toBe(true);
    expect(rl.check("a")).toBe(false);
    expect(rl.check("b")).toBe(true);
    now = 1000;
    expect(rl.check("a")).toBe(true);
  });
});

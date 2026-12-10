// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { LIMITS, buildIssue, createRateLimiter, isBot, parseReview } from "@/lib/review";

const form = (fields: Record<string, string>) => {
  const fd = new FormData();
  for (const [k, v] of Object.entries(fields)) fd.set(k, v);
  return fd;
};

const valid = {
  verdict: "dispute",
  target: "kdp-chl-14--r1",
  reasoning: "Член 40 съществува в друга редакция на закона, обнародвана по-късно.",
  sources: "https://dv.parliament.bg/…",
  name: "Иван Иванов",
  role: "адвокат",
  email: "reviewer@example.org",
};

describe("parseReview", () => {
  it("accepts a complete submission", () => {
    const r = parseReview(form(valid));
    expect(r.ok).toBe(true);
    if (r.ok) expect(r.data.email).toBe("reviewer@example.org");
  });

  it("requires verdict, target and reasoning", () => {
    const r = parseReview(form({ verdict: "maybe", target: "", reasoning: "кратко" }));
    expect(r.ok).toBe(false);
    if (!r.ok) expect(Object.keys(r.errors).sort()).toEqual(["reasoning", "target", "verdict"]);
  });

  it("enforces length caps", () => {
    const r = parseReview(form({ ...valid, reasoning: "я".repeat(LIMITS.reasoning + 1) }));
    expect(r.ok).toBe(false);
  });

  it("treats optional fields as optional and validates the email", () => {
    const r = parseReview(form({ verdict: "confirm", target: "zpp/chl-9", reasoning: valid.reasoning, email: "" }));
    expect(r.ok && r.data.email === undefined).toBe(true);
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
  const r = parseReview(form(valid));
  if (!r.ok) throw new Error("fixture invalid");
  const issue = buildIssue(r.data, { id: valid.target, kind: "dangling" }, "https://murtvichlenove.bg");

  it("never contains the reviewer's email", () => {
    expect(issue.body).not.toContain("reviewer@example.org");
    expect(issue.title).not.toContain("reviewer@example.org");
    expect(JSON.stringify(issue)).not.toContain("reviewer@example.org");
  });

  it("labels by verdict and embeds the target JSON", () => {
    expect(issue.labels).toEqual(["legal-review", "dispute"]);
    expect(issue.body).toContain('"kind": "dangling"');
    expect(issue.body).toContain(valid.reasoning);
    expect(issue.body).toContain("Иван Иванов, адвокат");
  });

  it("neutralises @-mentions", () => {
    const p = parseReview(form({ ...valid, reasoning: "Моля, @someone, вижте това внимателно." }));
    if (!p.ok) throw new Error("fixture invalid");
    expect(buildIssue(p.data, null, "x").body).not.toMatch(/@someone/);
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

// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { signalRanges } from "@/lib/buckets";
import { atomFeed, digestEntries, digestMarkdown } from "@/lib/digest";
import { demoDataset } from "./helpers";

const ds = demoDataset();

describe("digest", () => {
  const all = digestEntries(ds.acts, "bg", { limit: 1000 });

  it("lists every ДВ issue and every finding, each range of signals once, newest first", () => {
    const issues = ds.acts.reduce((n, a) => n + a.timeline.length, 0);
    const findings = ds.acts.reduce((n, a) => n + a.findings.filter((f) => f.tier !== "signal").length, 0);
    const ranges = ds.acts.reduce((n, a) => n + signalRanges(a.findings), 0);
    expect(all.filter((e) => e.kind === "issue")).toHaveLength(issues);
    expect(all.filter((e) => e.kind === "finding")).toHaveLength(findings);
    expect(all.filter((e) => e.kind === "signal")).toHaveLength(ranges);
    const dates = all.map((e) => e.date);
    expect([...dates].sort().reverse()).toEqual(dates);
    expect(new Set(all.map((e) => e.id)).size).toBe(all.length);
  });

  it("filters by date and limits", () => {
    const mid = all[Math.floor(all.length / 2)]!.date;
    expect(digestEntries(ds.acts, "bg", { since: mid }).every((e) => e.date >= mid)).toBe(true);
    expect(digestEntries(ds.acts, "bg", { limit: 3 })).toHaveLength(3);
  });

  it("writes a well-formed Atom feed with escaped text", () => {
    const feed = atomFeed(all, "bg", "2026-12-10T00:00:00Z");
    expect(feed.startsWith('<?xml version="1.0" encoding="utf-8"?>')).toBe(true);
    expect(feed.match(/<entry>/g)).toHaveLength(all.length);
    expect(feed.match(/<\/entry>/g)).toHaveLength(all.length);
    expect(feed).not.toMatch(/&(?!amp;|lt;|gt;|quot;)/);
    const tricky = atomFeed([{ kind: "issue", id: "x", date: "2026-01-01", title: "A & B <c>", summary: '"q"', url: "https://x/?a=1&b=2" }], "en", "2026-01-01T00:00:00Z");
    expect(tricky).toContain("A &amp; B &lt;c&gt;");
    expect(tricky).toContain("https://x/?a=1&amp;b=2");
  });

  it("writes a Markdown digest with the trust boundary on every break", () => {
    const md = digestMarkdown(all, "bg", "2020-01-01");
    expect(md).toMatch(/^# Нови неработещи препратки от/);
    for (const e of all.filter((x) => x.kind === "finding")) expect(md).toContain(e.url);
    expect(md).toContain("Машинно доказано");
  });
});

describe("committee kits", () => {
  it("maps every curated act in the corpus to a known committee", async () => {
    const { COMMITTEES } = await import("@/lib/committees");
    const { readFileSync } = await import("node:fs");
    const path = await import("node:path");
    const { REPO } = await import("./helpers");
    const index = JSON.parse(readFileSync(path.join(REPO, "data/export/index.json"), "utf8")) as {
      acts: { slug: string; curation?: string }[];
    };
    // automatic acts (docs/SCALE.md) are not yet assigned to committees
    for (const a of index.acts.filter((x) => x.curation !== "automatic")) {
      const c = COMMITTEES.acts[a.slug];
      expect(c, a.slug).toBeDefined();
      expect(COMMITTEES.committees[c!.committee], a.slug).toBeDefined();
      expect(c!.evidence.length).toBeGreaterThan(0);
    }
  });

  it("filters the digest to a committee's acts and heads it with the committee", () => {
    const only = new Set([ds.acts[0]!.summary.slug]);
    const e = digestEntries(ds.acts, "bg", { only, limit: 1000 });
    expect(e.length).toBeGreaterThan(0);
    expect(e.every((x) => x.url.includes(`/akt/${ds.acts[0]!.summary.slug}/`) || x.kind === "finding")).toBe(true);
    const md = digestMarkdown(e, "bg", undefined, { name: "Комисия по правни въпроси", url: "https://www.parliament.bg/bg/parliamentarycommittees/3816" });
    expect(md).toContain("За: Комисия по правни въпроси");
  });
});

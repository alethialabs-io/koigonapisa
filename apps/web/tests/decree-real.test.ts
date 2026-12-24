// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * The decree reader on real penalty decrees (issue #48). Each fixture in tests/fixtures/np/ is the
 * passage of a published court decision that reproduces a наказателно постановление or електронен
 * фиш (facts, dates, „в нарушение на …“, „на основание …“), anonymised. expected.json holds what a
 * lawyer reads in it, written by hand: the violation date and every cited provision as
 * `${pathLabel(path)} | ${act slug, else the act as written, else "-"}`.
 *
 * Where the reader is wrong today the case is listed in KNOWN with the reason and runs as
 * `it.fails`, so the suite stays green and a fix shows up as a failing `it.fails` to move out.
 */

import { readFileSync, readdirSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { pathLabel } from "@/lib/legal/path";
import type { Act, Index } from "@murtvi/schema";
import { checkDecree, checkReading, extractCitations, findDates, normaliseDecree, parseReading, readDecree, strippedReading, violationDate, type DecreeCheck } from "@/lib/legal/decree";
import { REPO, readJson } from "./helpers";

const DIR = path.join(REPO, "apps/web/tests/fixtures/np");
const index = readJson(path.join(REPO, "data/export/index.json")) as { acts: { slug: string; short: string; title: string }[] };
const names = index.acts.map((a) => ({ slug: a.slug, short: a.short, title: a.title }));

interface Expected {
  violationDate: string | null;
  citations: string[];
}
const expected = readJson(path.join(DIR, "expected.json")) as Record<string, Expected>;

/** The fixture text without its „# source:“ comment lines, normalised as the reader sees it. */
function decree(id: string): string {
  const raw = readFileSync(path.join(DIR, `${id}.txt`), "utf8");
  return normaliseDecree(
    raw
      .split("\n")
      .filter((l) => !l.startsWith("#"))
      .join("\n"),
  );
}

const read = (id: string) => {
  const t = decree(id);
  const citations = [...new Set(extractCitations(t, names).map((c) => `${pathLabel(c.path)} | ${c.act ?? c.actText ?? "-"}`))].sort();
  return { citations, date: violationDate(findDates(t)) ?? null };
};
/** An expected „path | act as written“: the act becomes its slug when the corpus has it, as the reader reports it. */
const expectedLabel = (label: string) => {
  const [p, act] = normaliseDecree(label).split(" | ") as [string, string];
  const known = extractCitations(`чл. 1 от ${act}`, names)[0]?.act;
  return `${p} | ${known ?? act}`;
};
const want = (id: string) => ({
  citations: [...new Set(expected[id]!.citations.map(expectedLabel))].sort(),
  date: expected[id]!.violationDate,
});

/** Cases the reader gets wrong today, with why. Keys: `<nn>/citations` or `<nn>/date`. */
const KNOWN: Record<string, string> = {
  "03/date": "no single violation date (unregistered for a period); reads the registration deadline",
  "05/citations": "act title cut at the anonymised „О. С.“ (a dot inside the title)",
  "06/citations": "„т.2 от Заповед …“ cites a point of an order without „чл.“; not read",
};

const ids = readdirSync(DIR)
  .filter((f) => /^\d+\.txt$/.test(f))
  .map((f) => f.slice(0, -4))
  .sort();

describe("real penalty decrees", () => {
  it("has at least 20 fixtures, each with expectations", () => {
    expect(ids.length).toBeGreaterThanOrEqual(20);
    expect(ids.filter((id) => !expected[id])).toEqual([]);
  });

  for (const id of ids) {
    const run = (k: "citations" | "date") => (KNOWN[`${id}/${k}`] ? it.fails : it);
    run("citations")(`${id}: citations${KNOWN[`${id}/citations`] ? ` (known: ${KNOWN[`${id}/citations`]})` : ""}`, () => {
      expect(read(id).citations).toEqual(want(id).citations);
    });
    run("date")(`${id}: violation date${KNOWN[`${id}/date`] ? ` (known: ${KNOWN[`${id}/date`]})` : ""}`, () => {
      expect(read(id).date).toBe(want(id).date);
    });
  }
});

describe("real penalty decrees, checked end to end", () => {
  const acts = index.acts.map((a) => readJson(path.join(REPO, "data/export/acts", `${a.slug}.json`)) as Act);
  const seeds = Object.fromEntries(
    index.acts.map((a) => {
      const c = readJson(path.join(REPO, "data/export/consolidation", `${a.slug}.json`)) as { seed?: unknown; unknownBase?: unknown; baseInForce?: string };
      return [a.slug, c.seed || c.unknownBase ? c.baseInForce : undefined];
    }),
  );
  const ds = { index: index as unknown as Index, acts, knownFrom: (act: string) => seeds[act] };
  const today = (index as unknown as Index).asOf;

  // Round np-0 (review/rounds/np-0, D1): ЗАНН and ДОПК cited before their seeds were reported
  // „absent“; the courts applied them as law in force. Before the seed nothing is checked (#110).
  it.each([["23", "dopk"]])("%s: %s cited before its seed is not checked, and never a defect", (id, act) => {
    const r = checkDecree(ds, readFileSync(path.join(DIR, `${id}.txt`), "utf8"), undefined, today) as DecreeCheck;
    const mine = r.links.filter((l) => l.citation.act === act);
    expect(mine.length).toBeGreaterThan(0);
    for (const l of mine) expect(l.result.type).toBe("before-seed");
    expect(r.counts.defects).toBe(0);
    expect(r.counts.unchecked).toBe(mine.length);
  });

  // #138: ЗАНН is rebuilt from its amendments in ДВ from бр. 94/1990 on. The provisions these
  // decrees cite (чл. 36, ал. 2; чл. 53) are named by those amendments: in force, words partly known.
  it.each([
    ["09", "zann"],
    ["10", "zann"],
  ])("%s: %s is checked from 1990 on, in force, its text rebuilt in part", (id, act) => {
    const r = checkDecree(ds, readFileSync(path.join(DIR, `${id}.txt`), "utf8"), undefined, today) as DecreeCheck;
    const mine = r.links.filter((l) => l.citation.act === act);
    expect(mine.length).toBeGreaterThan(0);
    for (const l of mine) {
      expect(l.result.type).toBe("verdict");
      if (l.result.type !== "verdict") continue;
      expect(l.result.verdict).toBe("ok");
      expect(l.result.version?.partial).toBe(true);
    }
    expect(r.counts.defects).toBe(0);
  });

  it("a covered act whose title is written with or without the article is still covered (D2)", () => {
    for (const [text, act] of [
      ["чл. 177 ал.1 т.2 от Закона за движение по пътищата", "zdvp"],
      ["чл. 185, ал. 2 от Закона за данъка върху добавената стойност", "zdds"],
      ["чл. 6 от Закона за движението по пътищата", "zdvp"],
    ] as const) {
      expect(extractCitations(normaliseDecree(text), names)[0]?.act, text).toBe(act);
    }
    // the expectation file maps titles through the reader itself, so these two are pinned here
    expect(read("07").citations).toContain("чл. 177, ал. 1, т. 2 | zdvp");
    expect(read("17").citations).toContain("чл. 185, ал. 2 | zdds");
  });

  it("a text amended after the violation shows, though the provision stays in force (W6)", () => {
    // 09: чл. 175, ал. 3 ЗДвП was amended by ДВ бр. 64/2025, in force 2025-09-06
    const r = checkDecree(ds, readFileSync(path.join(DIR, "09.txt"), "utf8"), undefined, today) as DecreeCheck;
    const l = r.links.find((x) => x.result.type === "verdict" && x.result.label.startsWith("чл. 175, ал. 3"));
    expect(l?.later.some((x) => x.amended?.year === 2025 && x.amended.number === 64)).toBe(true);
  });

  it.each([
    ["06", 2],
    ["08", 3],
    ["15", 2],
  ])("%s: one act written as title and as acronym is one row (D3)", (id, rows) => {
    const r = checkDecree(ds, readFileSync(path.join(DIR, `${id}.txt`), "utf8"), undefined, today) as DecreeCheck;
    expect(r.links).toHaveLength(rows);
  });

  it("a decree called „НП“ gives its date (D6)", () => {
    const dates = findDates(normaliseDecree("С НП № 507/12.03.2021 г. на началник сектор е наложено наказание за нарушение от 01.02.2021 г."));
    expect(dates.find((d) => d.iso === "2021-03-12")?.kind).toBe("decree");
  });

  for (const id of ids) {
    it(`${id}: the browser's stripped reading gives the server's result`, () => {
      const text = readFileSync(path.join(DIR, `${id}.txt`), "utf8");
      const whole = checkDecree(ds, text, undefined, today) as DecreeCheck;
      expect(whole.type).toBe("decree");
      const reading = parseReading(JSON.parse(JSON.stringify(strippedReading(readDecree(text, names)!))));
      expect(typeof reading).not.toBe("string");
      const split = checkReading(ds, reading as Exclude<typeof reading, string>, undefined, today) as DecreeCheck;
      expect(split.date).toBe(whole.date);
      expect(split.links.map((l) => [l.citation.raw, l.result.type])).toEqual(whole.links.map((l) => [l.citation.raw, l.result.type]));
    });
  }
});

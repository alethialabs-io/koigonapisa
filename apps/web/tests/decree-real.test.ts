// SPDX-FileCopyrightText: 2026 Alethia Labs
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
  const ds = { index: index as unknown as Index, acts };
  const today = (index as unknown as Index).asOf;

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

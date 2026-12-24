// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/** A decree check's link (#50): same verdicts as the original check, and no decree text in it. */

import { readFileSync, readdirSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import type { Act, Index } from "@murtvi/schema";
import { checkDecree, checkReading, type DecreeCheck } from "@/lib/legal/decree";
import { decreeFragment, readDecreeFragment } from "@/lib/legal/permalink";
import { REPO, readJson } from "./helpers";

const DIR = path.join(REPO, "apps/web/tests/fixtures/np");
const index = readJson(path.join(REPO, "data/export/index.json")) as Index;
const acts = index.acts.map((a) => readJson(path.join(REPO, "data/export/acts", `${a.slug}.json`)) as Act);
const ds = { index, acts };
const ids = readdirSync(DIR).filter((f) => f.endsWith(".txt")).map((f) => f.slice(0, -4)).sort();

/** What a reader of the report sees: per provision, its label, verdict and how often cited. */
const verdicts = (r: DecreeCheck) =>
  r.links.map((l) => ({
    label: l.result.type === "verdict" ? l.result.label : l.result.type,
    verdict: l.result.type === "verdict" ? l.result.verdict : null,
    count: l.count,
    role: l.citation.role ?? null,
    later: l.later,
  }));

describe("decree permalinks", () => {
  for (const id of ids) {
    it(`${id}: the link reproduces the check`, () => {
      const text = readFileSync(path.join(DIR, `${id}.txt`), "utf8");
      const whole = checkDecree(ds, text, undefined, index.asOf) as DecreeCheck;
      expect(whole.type).toBe("decree");
      expect(whole.links.length).toBeGreaterThan(0);
      const frag = decreeFragment(whole);
      const back = readDecreeFragment(`#${frag}`);
      expect(back).toBeDefined();
      const again = checkReading(ds, back!.reading, back!.date, index.asOf) as DecreeCheck;
      expect(again.date).toBe(whole.date);
      expect(again.decreeDate).toBe(whole.decreeDate);
      expect(verdicts(again)).toEqual(verdicts(whole));
    });
  }

  it("carries no words of the decree", () => {
    const text = readFileSync(path.join(DIR, `${ids[0]}.txt`), "utf8");
    const whole = checkDecree(ds, text, undefined, index.asOf) as DecreeCheck;
    const json = Buffer.from(decreeFragment(whole).slice(3), "base64url").toString("utf8");
    // only structure: no names, ЕГН, places or other words from the text
    const words = new Set(text.match(/[А-Яа-я]{5,}/g) ?? []);
    const leaked = [...words].filter((w) => json.includes(w) && !acts.some((a) => a.summary.title.includes(w)));
    expect(leaked).toEqual([]);
    expect(json).not.toMatch(/\d{10}/);
  });

  it("rejects what is not a valid link", () => {
    expect(readDecreeFragment("")).toBeUndefined();
    expect(readDecreeFragment("#np=@@@")).toBeUndefined();
    expect(readDecreeFragment(`#np=${Buffer.from('{"v":1,"t":[],"c":[{"p":[{"t":"x","n":1}]}]}').toString("base64url")}`)).toBeUndefined();
    expect(readDecreeFragment(`#np=${Buffer.from('{"v":1,"d":"x","t":[],"c":[{"p":[{"t":"art","n":1}]}]}').toString("base64url")}`)).toBeUndefined();
  });
});

// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { hashQuery } from "@/components/hash-to-query";
import { actHeadline } from "@/lib/buckets";
import { committeeLists, committeeRows, filterCommitteeRows } from "@/lib/committee-list";
import { COMMITTEES } from "@/lib/committees";
import { getActsLight, getIndex } from "@/lib/data";
import { committeeOf, facetCounts, filterActsBy, hrefWith, hrefWithout, many, pageParam, paginate, parseActFilter, promulgationYears, queryString } from "@/lib/list-query";

const acts = getIndex().acts;

describe("list query", () => {
  it("keeps only values it knows", () => {
    expect(parseActFilter({ vid: "toString", problemi: "x", komisia: "constructor", godina: "19x" })).toEqual({ q: "", vid: [], problemi: [], komisia: [], tip: [], izvor: [], defekt: [] });
    expect(parseActFilter({ vid: "kurirani", problemi: ["veroyatno", "ne"], godina: "2006", q: "  гпк " })).toMatchObject({ vid: ["kurirani"], problemi: ["veroyatno", "ne"], ot: 2006, do: 2006, q: "гпк" });
    expect(pageParam({ str: "3" })).toBe(3);
    for (const s of ["0", "-1", "1.5", "x", undefined]) expect(pageParam({ str: s })).toBe(1);
  });

  it("reads several values, repeated or comma-separated, and old single values", () => {
    expect(many("veroyatno,ne", ["da", "veroyatno", "ne"] as const)).toEqual(["veroyatno", "ne"]);
    expect(many(["ne", "veroyatno", "ne"], ["da", "veroyatno", "ne"] as const)).toEqual(["veroyatno", "ne"]);
    expect(many("veroyatno, x ,", ["veroyatno"] as const)).toEqual(["veroyatno"]);
    expect(many(undefined, ["a"] as const)).toEqual([]);
    expect(parseActFilter({ ot: "2010", do: "2001" })).toMatchObject({ ot: 2001, do: 2010 });
    expect(parseActFilter({ ot: "2010", godina: "1999" })).toMatchObject({ ot: 2010 });
    expect(parseActFilter({ ot: "2010" }).do).toBeUndefined();
  });

  it("writes lists comma-separated and takes one value out for a chip", () => {
    expect(queryString({ problemi: ["veroyatno", "ne"], vid: [], q: "" })).toBe("problemi=veroyatno,ne");
    expect(hrefWithout("/aktove", { problemi: ["veroyatno", "ne"], str: 2 }, "problemi", "ne")).toBe("/aktove?problemi=veroyatno");
    expect(hrefWithout("/aktove", { problemi: ["ne"] }, "problemi", "ne")).toBe("/aktove");
  });

  it("ORs within a filter and ANDs across, and counts each option given the others", () => {
    const both = filterActsBy(acts, parseActFilter({ vid: "kurirani,avtomatichni" }));
    expect(both.length).toBe(acts.length);
    const f = parseActFilter({ problemi: "veroyatno" });
    const n = facetCounts(acts, f, "vid", ["kurirani", "avtomatichni"] as const);
    expect(n.kurirani + n.avtomatichni).toBe(filterActsBy(acts, f).length);
    const years = promulgationYears(acts);
    if (years.length > 1) {
      const [hi, lo] = [years[0]!, years[years.length - 1]!];
      expect(filterActsBy(acts, parseActFilter({ ot: String(lo), do: String(hi) })).length).toBe(acts.filter((a) => a.promulgated).length);
    }
  });

  it("filters acts by curation, problems, committee and year", () => {
    const curated = filterActsBy(acts, parseActFilter({ vid: "kurirani" }));
    expect(curated.every((a) => a.curation !== "automatic")).toBe(true);
    expect(curated.length + filterActsBy(acts, parseActFilter({ vid: "avtomatichni" })).length).toBe(acts.length);

    const any = filterActsBy(acts, parseActFilter({ problemi: "da" }));
    const none = filterActsBy(acts, parseActFilter({ problemi: "ne" }));
    expect(any.length + none.length).toBe(acts.length);
    expect(filterActsBy(acts, parseActFilter({ problemi: "veroyatno" })).every((a) => a.health.findings.probable > 0)).toBe(true);
    expect(filterActsBy(acts, parseActFilter({ problemi: "za-proverka" })).every((a) => actHeadline(a).signals > 0)).toBe(true);

    const id = Object.keys(COMMITTEES.committees)[0]!;
    expect(filterActsBy(acts, parseActFilter({ komisia: id })).every((a) => committeeOf(a.slug) === id)).toBe(true);

    const year = promulgationYears(acts)[0];
    if (year) expect(filterActsBy(acts, parseActFilter({ godina: String(year) })).every((a) => a.promulgated?.year === year)).toBe(true);
    expect(filterActsBy(acts, parseActFilter({ q: "гпк" })).map((a) => a.slug)).toContain("gpk");
  });

  it("pages every row exactly once, a page past the end shows the last", () => {
    const xs = Array.from({ length: 123 }, (_, i) => i);
    const seen = [1, 2, 3].flatMap((p) => paginate(xs, p).rows);
    expect(seen).toEqual(xs);
    expect(paginate(xs, 3)).toMatchObject({ page: 3, pages: 3, from: 101, to: 123, total: 123 });
    expect(paginate(xs, 99).page).toBe(3);
    expect(paginate([], 1)).toMatchObject({ page: 1, pages: 1, from: 0, to: 0 });
  });

  it("writes links that keep the query, drop empties and go back to page 1 on a new filter", () => {
    expect(hrefWith("/aktove", { q: "гпк", vid: undefined, str: 3 }, { str: 4 })).toBe(`/aktove?q=${encodeURIComponent("гпк")}&str=4`);
    expect(hrefWith("/aktove", { q: "гпк", str: 3 }, { vid: "kurirani" })).toBe(`/aktove?q=${encodeURIComponent("гпк")}&vid=kurirani`);
    expect(hrefWith("/aktove", { str: 2 }, { str: 1 })).toBe("/aktove");
    expect(hrefWith("/aktove", {}, {})).toBe("/aktove");
  });
});

describe("/komisii rows", () => {
  const lists = committeeLists(getActsLight());
  const rows = committeeRows(lists);

  it("hold every problem of every list once, oldest first", () => {
    expect(rows.length).toBe(lists.reduce((n, l) => n + l.total, 0));
    const dates = rows.map((r) => r.finding.brokenSince?.date ?? "9999");
    expect([...dates].sort()).toEqual(dates);
  });

  it("filter by committee, act and year", () => {
    const l = lists.find((x) => x.total > 0);
    if (!l) return;
    expect(filterCommitteeRows(rows, { komisia: [l.id] }).length).toBe(l.total);
    const r = rows.find((x) => x.committee === l.id)!;
    expect(filterCommitteeRows(rows, { akt: [r.act] }).every((x) => x.act === r.act)).toBe(true);
    const y = r.finding.brokenSince?.date.slice(0, 4);
    if (y) expect(filterCommitteeRows(rows, { ot: Number(y), do: Number(y) }).every((x) => x.finding.brokenSince?.date.startsWith(y))).toBe(true);
  });
});

describe("old fragments become a query", () => {
  const rules = [
    { hash: "denominators", param: "izgled", value: "znamenateli" },
    { hash: "k-", param: "komisia" },
  ];
  it("maps exact and prefixed fragments", () => {
    expect(hashQuery("denominators", rules)).toEqual({ izgled: "znamenateli" });
    expect(hashQuery("k-pravni", rules)).toEqual({ komisia: "pravni" });
    expect(hashQuery("k-", rules)).toBeNull();
    expect(hashQuery("findings", rules)).toBeNull();
  });
});

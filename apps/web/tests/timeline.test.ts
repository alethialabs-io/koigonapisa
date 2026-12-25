// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Finding, Unit } from "@murtvi/schema";
import { describe, expect, it } from "vitest";
import { findingActiveAt, inSpan, isIsoDate, resolveDay, scrubberStops, stepStop, stopIndexAt, versionAt } from "@/lib/legal/timeline";
import { demoDataset } from "./helpers";

const unit = (spans: [string, string?][]): Pick<Unit, "versions"> => ({
  versions: spans.map(([from, to], i) => ({
    span: to ? { from, to } : { from },
    status: i === spans.length - 1 ? "repealed" : "live",
    cause: { type: "enacted" },
    text: `v${i}`,
  })),
});

describe("point-in-time version selection", () => {
  const u = unit([["2019-02-11", "2022-03-07"], ["2022-03-07"]]);

  it("picks the version whose half-open span contains the day", () => {
    expect(versionAt(u, "2019-02-11")?.text).toBe("v0");
    expect(versionAt(u, "2022-03-06")?.text).toBe("v0");
    expect(versionAt(u, "2022-03-07")?.text).toBe("v1"); // `to` is exclusive
    expect(versionAt(u, "2030-01-01")?.text).toBe("v1"); // open-ended
  });

  it("returns undefined before the first version", () => {
    expect(versionAt(u, "2019-02-10")).toBeUndefined();
  });

  it("inSpan is half-open", () => {
    expect(inSpan({ from: "2020-01-01", to: "2020-01-02" }, "2020-01-01")).toBe(true);
    expect(inSpan({ from: "2020-01-01", to: "2020-01-02" }, "2020-01-02")).toBe(false);
  });
});

describe("findings on a day", () => {
  const { acts } = demoDataset();
  const all = acts.flatMap((a) => a.findings);
  const refs = new Map(acts.flatMap((a) => a.references).map((r) => [r.id, r]));
  const unitOf = (f: Finding) => acts.find((a) => a.summary.slug === f.tgt.act)?.units.find((u) => u.slug === f.tgt.slug);
  const active = (id: string, day: string) => {
    const f = all.find((x) => x.id === id)!;
    return findingActiveAt(f, refs.get(f.reference), unitOf(f), day);
  };

  it("a repeal finding starts on the day the repeal takes effect", () => {
    expect(active("zpp-chl-9--r1", "2022-03-06")).toBe(false);
    expect(active("zpp-chl-9--r1", "2022-03-07")).toBe(true);
  });

  it("a pending finding heals when the target enters into force", () => {
    expect(active("kdp-chl-30--r2", "2026-03-15")).toBe(false); // citing text not yet amended
    expect(active("kdp-chl-30--r2", "2026-12-01")).toBe(true);
    expect(active("kdp-chl-30--r2", "2027-01-01")).toBe(false); // чл. 15а now in force
  });

  it("a dangling reference is broken from birth", () => {
    expect(active("kdp-chl-14--r1", "2020-07-06")).toBe(true);
    expect(active("kdp-chl-14--r1", "2020-07-05")).toBe(false);
  });
});

describe("scrubber stops", () => {
  const { index, acts } = demoDataset();
  const zpp = acts.find((a) => a.summary.slug === "zpp")!;
  const stops = scrubberStops([zpp], index.asOf);

  it("snap each ДВ issue to the day its change takes effect", () => {
    const s = stops.find((x) => x.dv?.number === 18 && x.dv.year === 2022)!;
    expect(s.day).toBe("2022-03-07");
  });

  it("include deferred entry into force and the evaluation date, sorted", () => {
    expect(stops.some((s) => s.day === "2027-01-01")).toBe(true);
    expect(stops.find((s) => s.day === index.asOf)?.asOf).toBe(true);
    expect([...stops].map((s) => s.day)).toEqual([...stops].map((s) => s.day).sort());
  });

  it("step by issue and by year", () => {
    expect(stepStop(stops, "2022-03-07", 1).day > "2022-03-07").toBe(true);
    expect(stepStop(stops, "2022-03-07", -1).day < "2022-03-07").toBe(true);
    const yearOn = stepStop(stops, "2019-02-11", 1, true);
    expect(yearOn.day >= "2020-02-11").toBe(true);
    expect(stepStop(stops, stops[0]!.day, -1)).toEqual(stops[0]);
    expect(stepStop(stops, stops.at(-1)!.day, 1)).toEqual(stops.at(-1));
  });

  it("stopIndexAt finds the stop in force", () => {
    expect(stops[stopIndexAt(stops, "2022-05-01")]!.day).toBe("2022-03-07");
  });
});

describe("?den= parsing", () => {
  it("accepts real ISO dates only", () => {
    expect(isIsoDate("2024-02-29")).toBe(true);
    expect(isIsoDate("2023-02-29")).toBe(false);
    expect(isIsoDate("2023-2-1")).toBe(false);
    expect(resolveDay("nonsense", "2026-12-01")).toBe("2026-12-01");
    expect(resolveDay("2020-01-01", "2026-12-01")).toBe("2020-01-01");
  });
});

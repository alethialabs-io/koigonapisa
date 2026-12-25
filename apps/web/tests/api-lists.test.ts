// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { linkHeader, listActs, listFindings, rawOf } from "@/lib/api-lists";
import { getIndex } from "@/lib/data";

describe("/api/v1/acts and /api/v1/findings read the site's filters", () => {
  it("reads repeated and comma-separated values alike", () => {
    expect(rawOf(new URLSearchParams("a=1&a=2&b=3"))).toEqual({ a: ["1", "2"], b: "3" });
    const a = listActs(rawOf(new URLSearchParams("vid=kurirani,avtomatichni")));
    const b = listActs(rawOf(new URLSearchParams("vid=kurirani&vid=avtomatichni")));
    expect(a.total).toBe(b.total);
    expect(a.total).toBe(getIndex().acts.length);
  });

  it("pages and filters findings by tier", () => {
    const all = listFindings({});
    const probable = listFindings({ problemi: "veroyatno" });
    expect(probable.findings.every((f) => f.tier === "probable")).toBe(true);
    expect(probable.total).toBeLessThanOrEqual(all.total);
    const page = listFindings({ limit: "2", offset: "1" });
    expect(page.findings.length).toBeLessThanOrEqual(2);
    if (all.total > 2) expect(page.findings[0]!.id).toBe(all.findings[1]!.id);
  });
});

describe("the Link header of a paged API list (RFC 8288)", () => {
  const url = new URL("https://example.org/api/v1/findings?problemi=veroyatno&limit=10&offset=20");
  it("points to first, prev, next and last, keeping the query", () => {
    expect(linkHeader(url, 45, 10, 20)).toBe(
      [
        '</api/v1/findings?problemi=veroyatno&limit=10>; rel="first"',
        '</api/v1/findings?problemi=veroyatno&limit=10&offset=10>; rel="prev"',
        '</api/v1/findings?problemi=veroyatno&limit=10&offset=30>; rel="next"',
        '</api/v1/findings?problemi=veroyatno&limit=10&offset=40>; rel="last"',
      ].join(", "),
    );
  });
  it("has no prev on the first page, no next on the last, nothing when one page holds all", () => {
    const first = new URL("https://example.org/api/v1/acts?limit=10");
    expect(linkHeader(first, 25, 10, 0)).not.toMatch(/rel="prev"/);
    expect(linkHeader(first, 25, 10, 0)).toMatch(/offset=10>; rel="next"/);
    expect(linkHeader(new URL("https://example.org/api/v1/acts?limit=10&offset=20"), 25, 10, 20)).not.toMatch(/rel="next"/);
    expect(linkHeader(first, 8, 10, 0)).toBeUndefined();
    // past the end: prev goes back to the last page that has rows
    expect(linkHeader(new URL("https://example.org/api/v1/acts?limit=10&offset=90"), 25, 10, 90)).toMatch(/offset=20>; rel="prev"/);
  });
});

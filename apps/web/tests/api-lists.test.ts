// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { listActs, listFindings, rawOf } from "@/lib/api-lists";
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

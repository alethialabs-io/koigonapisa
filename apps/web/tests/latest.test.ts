// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Finding } from "@murtvi/schema";
import { describe, expect, it } from "vitest";
import { pickLatest } from "@/lib/latest";

const f = (id: string, act: string, tier: Finding["tier"], date: string) => ({ id, act, tier, brokenSince: { date } }) as unknown as Finding;

describe("latest problems on the home page", () => {
  it("puts „Вероятно“ before „За проверка“, newest first, at most two per act", () => {
    const all = [
      f("zut-1", "zut", "signal", "2026-11-03"),
      f("zut-2", "zut", "signal", "2026-11-03"),
      f("zut-3", "zut", "signal", "2026-11-03"),
      f("zsv-1", "zsv", "probable", "2016-04-12"),
      f("zsv-2", "zsv", "probable", "2012-07-07"),
      f("zsv-3", "zsv", "probable", "2011-01-04"),
      f("apk-1", "apk", "probable", "2021-02-23"),
    ];
    expect(pickLatest(all, 6).map((x) => x.id)).toEqual(["apk-1", "zsv-1", "zsv-2", "zut-1", "zut-2"]);
    expect(pickLatest(all, 2).map((x) => x.id)).toEqual(["apk-1", "zsv-1"]);
  });
});

// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { clientKey, ingressClient, limited, RateLimiter } from "@/lib/rate-limit";

const L = { name: "t", perMinute: 5 };

describe("RateLimiter", () => {
  it("allows the budget, then refuses until the window slides", () => {
    let now = 100_000; // window [60 s, 120 s)
    const rl = new RateLimiter(() => now);
    const got = Array.from({ length: 7 }, () => rl.take("a", L).ok);
    expect(got).toEqual([true, true, true, true, true, false, false]);
    expect(rl.take("b", L).ok).toBe(true); // other clients are unaffected
    now = 150_000; // next window, half elapsed: 5 * 0.5 = 2.5 of the previous still count
    expect(rl.take("a", L).ok).toBe(true);
    expect(rl.take("a", L).ok).toBe(true);
    expect(rl.take("a", L).ok).toBe(false);
    now += 120_000;
    expect(rl.take("a", L).remaining).toBe(4);
  });

  it("holds a sustained load to the budget per minute", () => {
    let now = 0;
    const rl = new RateLimiter(() => now);
    let ok = 0;
    // 10 requests a second for 10 minutes.
    for (let i = 0; i < 6000; i++) {
      now = i * 100;
      if (rl.take("x", { name: "t", perMinute: 60 }).ok) ok++;
    }
    expect(ok).toBeGreaterThanOrEqual(10 * 60 - 60);
    expect(ok).toBeLessThanOrEqual(10 * 60 + 60);
  });
});

describe("limited", () => {
  const req = (ip: string) => new Request("https://x/api", { headers: { "x-forwarded-for": `${ip}, 10.0.0.1` } });

  it("adds RateLimit headers and answers 429 with Retry-After past the budget", async () => {
    const h = limited(L, async () => Response.json({ ok: true }), new RateLimiter(() => 0));
    for (let i = 0; i < 5; i++) expect((await h(req("1.2.3.4"))).status).toBe(200);
    const res = await h(req("1.2.3.4"));
    expect(res.status).toBe(429);
    expect(res.headers.get("Retry-After")).toBe("60");
    expect(res.headers.get("RateLimit-Limit")).toBe("5");
    expect((await h(req("5.6.7.8"))).headers.get("RateLimit-Remaining")).toBe("4");
  });

  it("keys on the first forwarded address", () => {
    expect(clientKey(req("9.9.9.9"))).toBe("9.9.9.9");
    expect(clientKey(new Request("https://x"))).toBe("unknown");
  });
});

describe("ingressClient: the address the ingress appended", () => {
  it("is the last X-Forwarded-For entry, which a client can't forge", () => {
    expect(ingressClient("6.6.6.6, 9.9.9.9")).toBe("9.9.9.9");
    expect(ingressClient(" 9.9.9.9 ")).toBe("9.9.9.9");
    expect(ingressClient("", "8.8.8.8")).toBe("8.8.8.8");
    expect(ingressClient(null)).toBe("unknown");
  });
});

// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Rate limits for the free public tier (#58): the API and /mcp are open and unauthenticated, so
 * each client (by IP) gets a budget per minute per endpoint. Sliding window over the current and
 * previous minute, kept in memory per server instance: an Azure Container Apps replica is
 * long-lived, so this bounds bursts from one client; Cloudflare and ACA ingress are the outer layer.
 * Responses carry the IETF `RateLimit-*` headers; a refusal is 429 with `Retry-After`.
 */

export interface Limit {
  /** Name shown in errors and used as part of the key. */
  name: string;
  /** Requests allowed per minute per client. */
  perMinute: number;
}

/** Budgets per endpoint; documented in the OpenAPI description and on /danni#api. */
export const LIMITS = {
  check: { name: "check", perMinute: 60 },
  checkDecree: { name: "check-decree", perMinute: 20 },
  search: { name: "search", perMinute: 120 },
  list: { name: "list", perMinute: 120 },
  mcp: { name: "mcp", perMinute: 60 },
  checkout: { name: "checkout", perMinute: 10 },
} as const satisfies Record<string, Limit>;

const WINDOW = 60_000;
const MAX_KEYS = 50_000;

interface Bucket {
  /** Start of the current window (ms). */
  start: number;
  current: number;
  previous: number;
}

export class RateLimiter {
  private buckets = new Map<string, Bucket>();

  constructor(private now: () => number = Date.now) {}

  /** Count one request for `key`; says whether it is allowed and what remains. */
  take(key: string, limit: Limit): { ok: boolean; remaining: number; reset: number } {
    const t = this.now();
    const start = t - (t % WINDOW);
    let b = this.buckets.get(key);
    if (!b) {
      if (this.buckets.size >= MAX_KEYS) this.prune(start);
      b = { start, current: 0, previous: 0 };
      this.buckets.set(key, b);
    } else if (b.start !== start) {
      b.previous = start - b.start === WINDOW ? b.current : 0;
      b.current = 0;
      b.start = start;
    }
    // Sliding estimate: the previous window's count weighted by how much of it still overlaps.
    const used = b.previous * (1 - (t - start) / WINDOW) + b.current;
    const reset = Math.ceil((start + WINDOW - t) / 1000);
    if (used + 1 > limit.perMinute) return { ok: false, remaining: 0, reset };
    b.current++;
    return { ok: true, remaining: Math.max(0, Math.floor(limit.perMinute - used - 1)), reset };
  }

  private prune(start: number) {
    for (const [k, b] of this.buckets) if (start - b.start > WINDOW) this.buckets.delete(k);
    // Still full (a flood of distinct clients): drop the oldest half rather than grow without bound.
    if (this.buckets.size >= MAX_KEYS) {
      let n = 0;
      for (const k of this.buckets.keys()) {
        if (n++ >= MAX_KEYS / 2) break;
        this.buckets.delete(k);
      }
    }
  }
}

const shared = new RateLimiter();

/**
 * The client's address as the Azure ingress saw it: the ingress (Envoy) appends the address
 * that connected to it to X-Forwarded-For, so the last entry is the one nobody upstream could
 * write. For limits that must hold against someone sending their own X-Forwarded-For (the
 * lawyers' sign-in): the first entry is whatever the client claims.
 */
export function ingressClient(forwardedFor: string | null | undefined, realIp?: string | null): string {
  const last = (forwardedFor ?? "")
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean)
    .pop();
  return last || realIp?.trim() || "unknown";
}

/** The client's address as the platform reports it; one shared bucket when unknown. */
export function clientKey(req: Request): string {
  const fwd = req.headers.get("x-forwarded-for")?.split(",")[0]?.trim();
  return fwd || req.headers.get("x-real-ip") || "unknown";
}

/** Wrap a route handler with a per-client budget. */
export function limited<A extends unknown[]>(limit: Limit, handler: (req: Request, ...rest: A) => Promise<Response> | Response, limiter = shared) {
  return async (req: Request, ...rest: A): Promise<Response> => {
    const r = limiter.take(`${limit.name}:${clientKey(req)}`, limit);
    const headers = {
      "RateLimit-Limit": String(limit.perMinute),
      "RateLimit-Remaining": String(r.remaining),
      "RateLimit-Reset": String(r.reset),
    };
    if (!r.ok) {
      return Response.json(
        { error: `Rate limit: at most ${limit.perMinute} requests a minute to ${limit.name}. The data is CC0: for bulk use, download the dataset instead.` },
        { status: 429, headers: { ...headers, "Retry-After": String(r.reset), "Cache-Control": "no-store" } },
      );
    }
    const res = await handler(req, ...rest);
    // Response headers may be immutable (e.g. from fetch); copy when needed.
    try {
      for (const [k, v] of Object.entries(headers)) res.headers.set(k, v);
      return res;
    } catch {
      const copy = new Response(res.body, res);
      for (const [k, v] of Object.entries(headers)) copy.headers.set(k, v);
      return copy;
    }
  };
}

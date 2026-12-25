// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Outbound requests whose address comes from outside (an OCSP URL in a certificate) or that
 * must stay on one host (a public register): http(s) only, default ports only, never a private,
 * loopback, link-local or otherwise internal address, no redirect off the host, a short
 * timeout and a cap on the answer's size. Node only.
 */

import { lookup } from "node:dns/promises";
import http from "node:http";
import https from "node:https";
import { isIP } from "node:net";

export type Resolve = (host: string) => Promise<string[]>;

const defaultResolve: Resolve = async (host) => (await lookup(host, { all: true, verbatim: true })).map((a) => a.address);

function v4(ip: string): number[] | undefined {
  const p = ip.split(".").map(Number);
  return p.length === 4 && p.every((n) => Number.isInteger(n) && n >= 0 && n <= 255) ? p : undefined;
}

/** An IPv6 address as eight 16-bit groups (an embedded dotted quad read as the last two). */
export function ipv6Groups(ip: string): number[] | undefined {
  let s = ip.toLowerCase().replace(/^\[|\]$/g, "").replace(/%.*$/, "");
  const quad = /(\d+\.\d+\.\d+\.\d+)$/.exec(s);
  if (quad) {
    const p = v4(quad[1]!);
    if (!p) return undefined;
    s = `${s.slice(0, -quad[1]!.length)}${((p[0]! << 8) | p[1]!).toString(16)}:${((p[2]! << 8) | p[3]!).toString(16)}`;
  }
  const halves = s.split("::");
  if (halves.length > 2) return undefined;
  const part = (x: string) => (x === "" ? [] : x.split(":"));
  const head = part(halves[0]!);
  const tail = halves.length === 2 ? part(halves[1]!) : [];
  const fill = halves.length === 2 ? 8 - head.length - tail.length : 0;
  if (fill < 0 || (halves.length === 1 && head.length !== 8)) return undefined;
  const groups = [...head, ...Array<string>(fill).fill("0"), ...tail].map((g) => (/^[0-9a-f]{1,4}$/.test(g) ? parseInt(g, 16) : NaN));
  return groups.length === 8 && groups.every((g) => !Number.isNaN(g)) ? groups : undefined;
}

const v4of = (hi: number, lo: number) => `${hi >> 8}.${hi & 255}.${lo >> 8}.${lo & 255}`;

/**
 * Whether `ip` is an address no request of ours may go to: private, loopback, link-local,
 * shared, multicast, reserved, documentation; in IPv6 also unique-local, link-local, multicast,
 * and every form that carries an IPv4 address (mapped ::ffff:0:0/96 in hex or dotted, compatible
 * ::/96, NAT64 64:ff9b::/96, 6to4 2002::/16, Teredo 2001::/32), judged by the IPv4 inside or
 * refused outright. Anything unparseable counts as internal.
 */
export function internalAddress(ip: string): boolean {
  const kind = isIP(ip.replace(/^\[|\]$/g, ""));
  if (kind === 4) {
    const [a, b] = v4(ip)!;
    return (
      a === 0 || a === 10 || a === 127 || a! >= 224 ||
      (a === 100 && b! >= 64 && b! <= 127) ||
      (a === 169 && b === 254) ||
      (a === 172 && b! >= 16 && b! <= 31) ||
      (a === 192 && b === 168) ||
      (a === 192 && b === 0) ||
      (a === 198 && (b === 18 || b === 19))
    );
  }
  if (kind !== 6) return true;
  const g = ipv6Groups(ip);
  if (!g) return true;
  const zeros = (n: number) => g.slice(0, n).every((x) => x === 0);
  if (zeros(8) || (zeros(7) && g[7] === 1)) return true; // :: and ::1
  if (zeros(5) && g[5] === 0xffff) return internalAddress(v4of(g[6]!, g[7]!)); // mapped
  if (zeros(6)) return true; // IPv4-compatible (deprecated)
  if (g[0] === 0x64 && g[1] === 0xff9b) return true; // NAT64
  if (g[0] === 0x2002) return true; // 6to4
  if (g[0] === 0x2001 && (g[1] === 0 || g[1] === 0xdb8)) return true; // Teredo, documentation
  return (g[0]! & 0xfe00) === 0xfc00 || (g[0]! & 0xffc0) === 0xfe80 || (g[0]! & 0xff00) === 0xff00;
}

/** The URL, if it is http(s) on a default port to a host that resolves only to public addresses. */
export async function publicUrl(raw: string, resolve: Resolve = defaultResolve): Promise<URL | undefined> {
  return (await publicTarget(raw, resolve))?.url;
}

/**
 * The URL and the public address checked for it: the request then goes to that address
 * (pinnedRequest), so a second DNS answer (rebinding) can't send it elsewhere.
 */
export async function publicTarget(raw: string, resolve: Resolve = defaultResolve): Promise<{ url: URL; address: string } | undefined> {
  let url: URL;
  try {
    url = new URL(raw);
  } catch {
    return undefined;
  }
  if (url.protocol !== "http:" && url.protocol !== "https:") return undefined;
  if (url.port !== "" || url.username || url.password) return undefined;
  const host = url.hostname.replace(/^\[|\]$/g, "");
  if (!host || host === "localhost" || host.endsWith(".localhost") || host.endsWith(".internal") || host.endsWith(".local")) return undefined;
  let addrs: string[];
  try {
    addrs = isIP(host) ? [host] : await resolve(host);
  } catch {
    return undefined;
  }
  if (!addrs.length || addrs.some(internalAddress)) return undefined;
  return { url, address: addrs[0]! };
}

export interface PinnedAnswer {
  status: number;
  body: Uint8Array | undefined;
}

/**
 * One request to `url` at the already checked `address`: TLS still checks the URL's host name,
 * no redirects are followed, `timeoutMs` for the whole exchange, a body over `cap` bytes is
 * `undefined`.
 */
export function pinnedRequest(
  url: URL,
  address: string,
  init: { method: string; headers: Record<string, string>; body?: Uint8Array },
  cap: number,
  timeoutMs: number,
): Promise<PinnedAnswer> {
  const lib = url.protocol === "https:" ? https : http;
  const family = isIP(address) === 6 ? 6 : 4;
  return new Promise((resolve, reject) => {
    const req = lib.request(
      url,
      {
        method: init.method,
        headers: { ...init.headers, ...(init.body ? { "Content-Length": String(init.body.length) } : {}) },
        lookup: (_host, opts, cb) => {
          const o = opts as { all?: boolean };
          if (o.all) (cb as unknown as (e: null, a: { address: string; family: number }[]) => void)(null, [{ address, family }]);
          else (cb as (e: null, a: string, f: number) => void)(null, address, family);
        },
        timeout: timeoutMs,
      },
      (res) => {
        const parts: Buffer[] = [];
        let size = 0;
        let over = false;
        res.on("data", (chunk: Buffer) => {
          size += chunk.length;
          if (size > cap) {
            over = true;
            res.destroy();
            return;
          }
          parts.push(chunk);
        });
        const finish = () => resolve({ status: res.statusCode ?? 0, body: over ? undefined : new Uint8Array(Buffer.concat(parts)) });
        res.on("end", finish);
        res.on("close", finish);
        res.on("error", () => resolve({ status: res.statusCode ?? 0, body: undefined }));
      },
    );
    const timer = setTimeout(() => req.destroy(new Error("timeout")), timeoutMs);
    req.on("close", () => clearTimeout(timer));
    req.on("timeout", () => req.destroy(new Error("timeout")));
    req.on("error", reject);
    if (init.body) req.write(init.body);
    req.end();
  });
}

/** The body, or undefined when it is longer than `cap` bytes (reading stops there). */
export async function readCapped(res: Response, cap: number): Promise<Uint8Array | undefined> {
  const declared = Number(res.headers.get("content-length"));
  if (Number.isFinite(declared) && declared > cap) {
    await res.body?.cancel().catch(() => undefined);
    return undefined;
  }
  if (!res.body) {
    const all = new Uint8Array(await res.arrayBuffer());
    return all.length > cap ? undefined : all;
  }
  const reader = res.body.getReader();
  const parts: Uint8Array[] = [];
  let size = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    size += value.length;
    if (size > cap) {
      await reader.cancel().catch(() => undefined);
      return undefined;
    }
    parts.push(value);
  }
  const out = new Uint8Array(size);
  let at = 0;
  for (const p of parts) {
    out.set(p, at);
    at += p.length;
  }
  return out;
}

/**
 * A request that stays on `url`'s host: redirects are followed (at most 3) only to the same
 * host over https; anything else is an error. The caller fixes the host.
 */
export async function fetchSameHost(url: string, init: RequestInit, f: typeof fetch = fetch, timeoutMs = 15_000): Promise<Response> {
  const host = new URL(url).host;
  let current = url;
  for (let hop = 0; hop < 4; hop++) {
    const res = await f(current, { ...init, redirect: "manual", signal: AbortSignal.timeout(timeoutMs) });
    if (res.status < 300 || res.status >= 400) return res;
    const next = res.headers.get("location");
    await res.body?.cancel().catch(() => undefined);
    if (!next) throw new Error("redirect without location");
    const to = new URL(next, current);
    if (to.host !== host || to.protocol !== "https:") throw new Error("redirect off the register's host");
    current = to.toString();
    // a redirect after a POST is read with GET, as browsers do
    if (res.status === 301 || res.status === 302 || res.status === 303) init = { ...init, method: "GET", body: undefined };
  }
  throw new Error("too many redirects");
}

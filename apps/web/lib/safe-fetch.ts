// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Outbound requests whose address comes from outside (an OCSP URL in a certificate) or that
 * must stay on one host (a public register): http(s) only, default ports only, never a private,
 * loopback, link-local or otherwise internal address, no redirect off the host, a short
 * timeout and a cap on the answer's size. Node only.
 */

import { lookup } from "node:dns/promises";
import { isIP } from "node:net";

export type Resolve = (host: string) => Promise<string[]>;

const defaultResolve: Resolve = async (host) => (await lookup(host, { all: true, verbatim: true })).map((a) => a.address);

function v4(ip: string): number[] | undefined {
  const p = ip.split(".").map(Number);
  return p.length === 4 && p.every((n) => Number.isInteger(n) && n >= 0 && n <= 255) ? p : undefined;
}

/** Whether `ip` is an address no request of ours may go to (RFC 1918, loopback, link-local, …). */
export function internalAddress(ip: string): boolean {
  const kind = isIP(ip);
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
  if (kind === 6) {
    const s = ip.toLowerCase().replace(/^\[|\]$/g, "");
    const mapped = /^(?:0*:)*:?ffff:(\d+\.\d+\.\d+\.\d+)$/.exec(s);
    if (mapped) return internalAddress(mapped[1]!);
    if (s === "::" || s === "::1") return true;
    const first = parseInt(s.split(":")[0] || "0", 16);
    return (first & 0xfe00) === 0xfc00 || (first & 0xffc0) === 0xfe80 || (first & 0xff00) === 0xff00 || s.startsWith("64:ff9b:") || s.startsWith("2001:db8:");
  }
  return true;
}

/** The URL, if it is http(s) on a default port to a host that resolves only to public addresses. */
export async function publicUrl(raw: string, resolve: Resolve = defaultResolve): Promise<URL | undefined> {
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
  try {
    const addrs = isIP(host) ? [host] : await resolve(host);
    if (!addrs.length || addrs.some(internalAddress)) return undefined;
  } catch {
    return undefined;
  }
  return url;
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

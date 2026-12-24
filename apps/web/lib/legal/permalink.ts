// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * A link that reproduces a decree check without the decree (#50). A penalty decree names a
 * person, an ЕГН and an address, so the link never carries text: only the citations as
 * read (path, act, role), how often each was cited, and the dates the check used. It sits
 * in the URL fragment, which browsers do not send to the server.
 */

import { parseReading, type DecreeCheck, type DecreeReading } from "./decree";
import { pathLabel, type Seg } from "./path";

interface Packed {
  v: 1;
  /** The day checked, when the user gave it or none was found (so "today" stays that day). */
  d?: string;
  /** Dates read from the decree: [iso, kind, strong?]. */
  t: [string, string, 1?][];
  c: { p: Seg[]; a?: string; x?: string; r?: string; n?: number }[];
}

const b64url = (s: string) =>
  btoa(String.fromCharCode(...new TextEncoder().encode(s))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const unb64url = (s: string) =>
  new TextDecoder().decode(Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/")), (ch) => ch.charCodeAt(0)));

/** The fragment (without "#") for a finished check. */
export function decreeFragment(r: DecreeCheck): string {
  const p: Packed = {
    v: 1,
    ...(r.dateSource !== "found" && r.dateSource !== "guessed" ? { d: r.date } : {}),
    t: r.dates.map((x) => (x.strong ? [x.iso, x.kind, 1] : [x.iso, x.kind])),
    c: r.links.map(({ citation: c, count }) => ({
      p: c.path,
      ...(c.act ? { a: c.act } : {}),
      ...(c.actText ? { x: c.actText } : {}),
      ...(c.role ? { r: c.role } : {}),
      ...(count > 1 ? { n: count } : {}),
    })),
  };
  return `np=${b64url(JSON.stringify(p))}`;
}

/** The reading and date a fragment stands for; undefined when it is not one or is malformed. */
export function readDecreeFragment(hash: string): { reading: DecreeReading; date?: string } | undefined {
  const m = /^#?np=([A-Za-z0-9_-]{1,40000})$/.exec(hash);
  if (!m) return undefined;
  let p: Packed;
  try {
    p = JSON.parse(unb64url(m[1]!)) as Packed;
  } catch {
    return undefined;
  }
  if (!p || p.v !== 1 || !Array.isArray(p.c) || !Array.isArray(p.t) || p.c.length > 1000) return undefined;
  const citations = p.c.flatMap((c) => {
    const one = { start: 0, end: 0, raw: "", path: c.p, act: c.a, actText: c.x, role: c.r };
    const n = Number.isInteger(c.n) && (c.n as number) > 1 ? Math.min(c.n as number, 50) : 1;
    try {
      one.raw = `${pathLabel(c.p)}${c.x ? ` от ${c.x}` : ""}`.slice(0, 400);
    } catch {
      return [];
    }
    return Array.from({ length: n }, () => ({ ...one }));
  });
  const reading = parseReading({
    citations,
    dates: p.t.map(([iso, kind, strong]) => ({ iso, kind, ...(strong ? { strong: true } : {}) })),
    unread: [],
    truncated: false,
  });
  if (typeof reading === "string" || reading.citations.length === 0) return undefined;
  if (p.d !== undefined && !/^\d{4}-\d{2}-\d{2}$/.test(p.d)) return undefined;
  return { reading, ...(p.d ? { date: p.d } : {}) };
}

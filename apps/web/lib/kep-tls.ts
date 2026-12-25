// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Signing in with a КЕП on a card or USB token, with no document (docs/research-lawyer-auth.md
 * §5). The browser presents the certificate in the TLS handshake to a small gateway on its own
 * subdomain (kep-gateway/), which terminates TLS itself and asks with an empty CA list (an Azure
 * HTTP ingress named only foreign CAs, so browsers offered no Bulgarian card), and hands the
 * certificate on in the X-Forwarded-Client-Cert shape (`xfccFromPeer`). The gateway checks the certificate (kep-cert.ts) and hands
 * the main site a sealed, short-lived answer bound to a code the main site issued:
 *
 *   1. main site: a fresh code (nonce), sealed twice: `r` for the gateway (KEP_GATEWAY_SECRET)
 *      and `s` for itself (LAWYER_SECRET, purpose kep-tls-state, with the form's details); the code is also bound to
 *      this browser in a sealed cookie. Redirect to the gateway with `r` and `s`.
 *   2. gateway: TLS asks for the certificate, the card asks for the PIN. It reads the header
 *      (exactly one certificate element, else refused), checks the certificate and seals the
 *      answer `a` (KEP_GATEWAY_SECRET, 2 minutes) with the code. A page posts `s` and `a` back to
 *      the main site (a same-site POST, so the main site's Lax cookie comes along).
 *   3. main site: `a` and `s` carry the same code as this browser's cookie, the code was not used
 *      before, then the same steps as a signed file (lawyer-flow.ts).
 *
 * This module holds the gateway's side (pure: `gateway`) and the parts both sides share. No
 * Next.js, imports with `.ts`: the gateway runs it with Node's type stripping.
 */

import { createHash } from "node:crypto";
import * as pkijs from "pkijs";
import { checkClientCert, type KepFailure, type RevocationCheck, type TrustedList } from "./kep-cert.ts";
import { seal, unseal } from "./seal.ts";

/** The header an Envoy ingress forwards the client certificate in (and the shape `xfccFromPeer` writes). */
export const XFCC = "x-forwarded-client-cert";
/** The gateway's request (`r`) and the main site's own state (`s`) are valid this long. */
export const TLS_REQUEST_TTL = 10 * 60 * 1000;
/** The gateway's answer (`a`) is valid this long: the browser posts it at once. */
export const TLS_ASSERTION_TTL = 2 * 60 * 1000;
/** Where the gateway posts its answer on the main site. */
export const TLS_RETURN_PATH = "/api/lawyer/kep-tls";
/** Sealed tokens are base64url; anything longer than this is not ours. */
const MAX_TOKEN = 8192;
const MAX_HEADER = 64 * 1024;
/** The fields Envoy writes in X-Forwarded-Client-Cert; any other key is refused. */
const XFCC_KEYS = new Set(["by", "hash", "cert", "chain", "subject", "uri", "dns"]);
/** Fields whose quoted value may contain backslash escapes (a subject such as `O=A\, B`). */
const ESCAPED_KEYS = new Set(["subject", "uri", "dns"]);

/** A usable gateway secret: at least 32 characters, different from LAWYER_SECRET. */
export function gatewaySecret(env: NodeJS.ProcessEnv = process.env): string | undefined {
  const s = env.KEP_GATEWAY_SECRET;
  return s && s.length >= 32 && s !== env.LAWYER_SECRET ? s : undefined;
}

/** The gateway's origin (KEP_GATEWAY_URL), when the card route is configured. */
export function gatewayOrigin(env: NodeJS.ProcessEnv = process.env): string | undefined {
  const raw = env.KEP_GATEWAY_URL;
  if (!raw) return undefined;
  try {
    const u = new URL(raw);
    return u.protocol === "https:" || (u.protocol === "http:" && env.NODE_ENV !== "production") ? u.origin : undefined;
  } catch {
    return undefined;
  }
}

/** `r`: what the gateway needs from the main site, only the code. */
export interface TlsRequest {
  v: 1;
  nonce: string;
}

export type TlsFailure = KepFailure | "no-certificate";

/** `a`: the gateway's answer. `serial` is the personal number, only for keying (seal.ts personKey). */
export type TlsAssertion =
  | { v: 1; nonce: string; ok: true; name: string; tsp: string; serial?: string }
  | { v: 1; nonce: string; ok: false; reason: TlsFailure };

export const isToken = (t: unknown): t is string => typeof t === "string" && t.length > 0 && t.length <= MAX_TOKEN && /^[A-Za-z0-9_-]+$/.test(t);

// --------------------------------------------------------------------------- the header

export type XfccResult = { ok: true; leaf: pkijs.Certificate; pool: pkijs.Certificate[] } | { ok: false; reason: "missing" | "ambiguous" | "malformed" };

/** Splits on `sep` outside double quotes (Envoy's XFCC grammar; a backslash escapes in quotes). */
function splitOutside(s: string, sep: string): string[] {
  const out: string[] = [];
  let cur = "";
  let quoted = false;
  for (let i = 0; i < s.length; i++) {
    const ch = s[i]!;
    if (quoted && ch === "\\" && i + 1 < s.length) {
      cur += ch + s[++i];
      continue;
    }
    if (ch === '"') quoted = !quoted;
    if (ch === sep && !quoted) {
      out.push(cur);
      cur = "";
    } else cur += ch;
  }
  if (quoted) throw new Error("unbalanced quotes");
  out.push(cur);
  return out;
}

function pemBlocks(raw: string): Uint8Array[] | undefined {
  let v = raw.trim();
  if (v.startsWith('"') && v.endsWith('"')) v = v.slice(1, -1);
  if (v.includes("%")) {
    try {
      v = decodeURIComponent(v);
    } catch {
      return undefined;
    }
  }
  const blocks = [...v.matchAll(/-----BEGIN CERTIFICATE-----([\s\S]*?)-----END CERTIFICATE-----/g)].map((m) => m[1]!.replace(/\s+/g, ""));
  // a bare base64 DER (no armour) is one certificate
  if (!blocks.length && /^[A-Za-z0-9+/=\s]+$/.test(v) && v.trim()) blocks.push(v.replace(/\s+/g, ""));
  if (blocks.some((b) => !/^[A-Za-z0-9+/]+=*$/.test(b))) return undefined;
  return blocks.map((b) => new Uint8Array(Buffer.from(b, "base64")));
}

const parseCert = (der: Uint8Array) => pkijs.Certificate.fromBER(der.slice().buffer);

/**
 * The certificate in the ingress's X-Forwarded-Client-Cert header. Exactly one element: Envoy
 * either replaces a header the client sent or appends its own element after it, so two
 * elements (or two header lines, which Node joins with a comma) mean someone tried to pass their
 * own; refused. One `Cert` (PEM, URL-encoded or not), an optional `Chain` of intermediates, and
 * a `Hash` that, when it is a SHA-256 hex digest, must be the certificate's.
 */
export function parseXfcc(value: string | string[] | undefined | null): XfccResult {
  if (Array.isArray(value)) return value.length === 1 ? parseXfcc(value[0]) : { ok: false, reason: value.length ? "ambiguous" : "missing" };
  if (value === undefined || value === null || !value.trim()) return { ok: false, reason: "missing" };
  if (value.length > MAX_HEADER) return { ok: false, reason: "malformed" };
  let elements: string[];
  try {
    elements = splitOutside(value, ",").filter((e) => e.trim());
  } catch {
    return { ok: false, reason: "malformed" };
  }
  if (elements.length !== 1) return { ok: false, reason: elements.length ? "ambiguous" : "missing" };
  const fields = new Map<string, string[]>();
  try {
    for (const pair of splitOutside(elements[0]!, ";")) {
      if (!pair.trim()) continue;
      const eq = pair.indexOf("=");
      if (eq <= 0) return { ok: false, reason: "malformed" };
      const k = pair.slice(0, eq).trim().toLowerCase();
      const v = pair.slice(eq + 1).trim();
      if (!XFCC_KEYS.has(k)) return { ok: false, reason: "malformed" };
      // a value is bare, or quoted once around text with no quote or backslash inside: nothing a
      // client could use to make its own element swallow the separator before the ingress's
      // (the DN-like fields may carry RFC 2253 escapes: one quoted run, every backslash escaping one character)
      const clean = ESCAPED_KEYS.has(k) ? /^"(?:[^"\\]|\\.)*"$|^[^"\\]*$/ : /^"[^"\\]*"$|^[^"\\]*$/;
      if (!clean.test(v)) return { ok: false, reason: "malformed" };
      fields.set(k, [...(fields.get(k) ?? []), v]);
    }
  } catch {
    return { ok: false, reason: "malformed" };
  }
  const certField = fields.get("cert");
  if (!certField) return { ok: false, reason: "missing" };
  if (certField.length !== 1 || (fields.get("hash")?.length ?? 0) > 1 || (fields.get("chain")?.length ?? 0) > 1) return { ok: false, reason: "ambiguous" };
  const leafDer = pemBlocks(certField[0]!);
  if (!leafDer || leafDer.length !== 1) return { ok: false, reason: leafDer && leafDer.length > 1 ? "ambiguous" : "malformed" };
  // the ingress always sends the certificate's SHA-256: required, and it must be this certificate's
  const hash = fields.get("hash")?.[0]?.trim().replace(/^"|"$/g, "");
  if (!hash || !/^[0-9a-f]{64}$/i.test(hash) || createHash("sha256").update(leafDer[0]!).digest("hex") !== hash.toLowerCase()) {
    return { ok: false, reason: "malformed" };
  }
  const chainField = fields.get("chain")?.[0];
  const chainDer = chainField ? pemBlocks(chainField) : [];
  if (!chainDer || chainDer.length > 5) return { ok: false, reason: "malformed" };
  try {
    return { ok: true, leaf: parseCert(leafDer[0]!), pool: chainDer.map(parseCert) };
  } catch {
    return { ok: false, reason: "malformed" };
  }
}

// --------------------------------------------------------------------------- TLS in the gateway itself

const pemOf = (der: Uint8Array) => `-----BEGIN CERTIFICATE-----\n${Buffer.from(der).toString("base64").match(/.{1,64}/g)!.join("\n")}\n-----END CERTIFICATE-----\n`;

/**
 * When the gateway terminates TLS itself (KEP_TLS_HOSTS, kep-gateway/server.ts), the certificate
 * comes from its own handshake, not from a header: this writes it in the ingress's header shape, so
 * `gateway` reads both the same way. A header the client sent is never looked at. At most five
 * certificates of the chain the browser sent, the leaf's own copy dropped.
 */
export function xfccFromPeer(leaf: Uint8Array | undefined, chain: Uint8Array[] = []): string | undefined {
  if (!leaf || !leaf.length) return undefined;
  const lb = Buffer.from(leaf);
  const rest = chain.filter((c) => c.length && !Buffer.from(c).equals(lb)).slice(0, 5);
  const hash = createHash("sha256").update(leaf).digest("hex");
  return `Hash=${hash};Cert="${encodeURIComponent(pemOf(leaf))}"${rest.length ? `;Chain="${encodeURIComponent(rest.map(pemOf).join(""))}"` : ""}`;
}

/**
 * The CA names the gateway's TLS CertificateRequest carries (PEM, for Node's `ca`): the
 * certificates of the Bulgarian trusted list's e-signature services. Browsers offer only the
 * client certificates issued under one of these names (Chrome shows no picker at all when none
 * matches), so this list must hold the issuers of real cards: Evrotrust, B-Trust, InfoNotary...
 * The chain is still checked against the same list by `gateway`; this is only the browser's hint.
 */
export function clientCaHints(tl: TrustedList): string[] {
  const out = new Set<string>();
  for (const s of tl.services) {
    if (!s.forESig) continue;
    for (const b64 of s.certs) {
      try {
        const der = new Uint8Array(Buffer.from(b64, "base64"));
        pkijs.Certificate.fromBER(der.slice().buffer);
        out.add(pemOf(der));
      } catch {
        // unreadable: no hint
      }
    }
  }
  return [...out];
}

// --------------------------------------------------------------------------- the gateway

export interface GatewayRequest {
  method: string;
  /** Path and query, as the request line has it. */
  url: string;
  xfcc: string | string[] | undefined;
  /** The client's address as the ingress saw it (rate limits). */
  client: string;
}

export interface GatewayResponse {
  status: number;
  headers: Record<string, string>;
  body: string;
}

export interface GatewayEnv {
  /** KEP_GATEWAY_SECRET. */
  secret: string;
  /** The main site's origin (KEP_MAIN_ORIGIN), where the answer is posted. */
  main: string;
  trusted: TrustedList;
  /** Per client address: false when over the limit. */
  allow: (client: string) => boolean;
  revocation?: RevocationCheck;
  now?: () => number;
}

const AUTO_POST = 'document.getElementById("f").submit();';
const AUTO_POST_HASH = createHash("sha256").update(AUTO_POST).digest("base64");

const escapeHtml = (s: string) => s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

function page(status: number, main: string, title: string, body: string, script = false): GatewayResponse {
  return {
    status,
    headers: {
      "Content-Type": "text/html; charset=utf-8",
      "Cache-Control": "no-store",
      "Content-Security-Policy": `default-src 'none'; style-src 'unsafe-inline'; script-src ${script ? `'sha256-${AUTO_POST_HASH}'` : "'none'"}; form-action ${main}; frame-ancestors 'none'; base-uri 'none'`,
      // not no-referrer: under it a browser sends `Origin: null` with the form's POST, and the main
      // site accepts the answer only from the gateway's origin; the URL's tokens never leave the host
      "Referrer-Policy": "strict-origin",
      "X-Content-Type-Options": "nosniff",
      "X-Frame-Options": "DENY",
      "Strict-Transport-Security": "max-age=31536000",
    },
    body: `<!doctype html><html lang="bg"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>${escapeHtml(title)}</title></head><body style="font:16px/1.5 system-ui,sans-serif;max-width:32rem;margin:4rem auto;padding:0 1rem">${body}</body></html>`,
  };
}

const json = (status: number, data: unknown): GatewayResponse => ({
  status,
  headers: { "Content-Type": "application/json", "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff" },
  body: JSON.stringify(data),
});

/** Counts the header's elements, for the runbook's spoofing check; never echoes the certificate. */
function xfccShape(xfcc: GatewayRequest["xfcc"]): { lines: number; elements: number; cert: boolean } {
  const lines = Array.isArray(xfcc) ? xfcc.length : xfcc ? 1 : 0;
  const joined = Array.isArray(xfcc) ? xfcc.join(",") : (xfcc ?? "");
  let elements = 0;
  try {
    elements = joined ? splitOutside(joined, ",").filter((e) => e.trim()).length : 0;
  } catch {
    elements = -1;
  }
  return { lines, elements, cert: parseXfcc(xfcc).ok };
}

/**
 * The gateway: `GET /?r=…&s=…` checks the certificate and posts the sealed answer back to the
 * main site; `/healthz` for the platform's probe; `/xfcc` for the runbook's check that the
 * ingress replaces a header a client sends. Anything else is 404.
 */
export async function gateway(req: GatewayRequest, env: GatewayEnv): Promise<GatewayResponse> {
  const url = new URL(req.url, "https://gateway.invalid");
  const now = env.now ?? Date.now;
  const back = `<p><a href="${escapeHtml(env.main)}/za-yuristi">koigonapisa.bg</a></p>`;
  if (req.method !== "GET" && req.method !== "HEAD") return json(405, { error: "method" });
  if (url.pathname === "/healthz") return json(200, { ok: true });
  if (url.pathname === "/xfcc") return json(200, xfccShape(req.xfcc));
  if (url.pathname !== "/") return json(404, { error: "not found" });

  const r = url.searchParams.get("r");
  const s = url.searchParams.get("s");
  const request = isToken(r) ? unseal<TlsRequest>(r, "kep-tls-req", env.secret, now()) : undefined;
  if (!request || request.v !== 1 || !/^[0-9a-f]{20}$/.test(request.nonce) || !isToken(s)) {
    return page(400, env.main, "Връзката е изтекла", `<h1>Връзката е изтекла</h1><p>Върнете се на сайта и започнете отново.</p>${back}`);
  }
  if (!env.allow(req.client)) return page(429, env.main, "Твърде много опити", `<h1>Твърде много опити</h1><p>Опитайте отново след час.</p>${back}`);

  const header = parseXfcc(req.xfcc);
  let answer: TlsAssertion;
  if (!header.ok) answer = { v: 1, nonce: request.nonce, ok: false, reason: "no-certificate" };
  else {
    const res = await checkClientCert(header.leaf, header.pool, { trusted: env.trusted, now: new Date(now()), ...(env.revocation ? { revocation: env.revocation } : {}) });
    answer = res.ok
      ? { v: 1, nonce: request.nonce, ok: true, name: res.name, tsp: res.tsp, ...(res.serial ? { serial: res.serial } : {}) }
      : { v: 1, nonce: request.nonce, ok: false, reason: res.reason };
  }
  const a = seal(answer, "kep-tls", env.secret, TLS_ASSERTION_TTL, now());
  const action = `${env.main}${TLS_RETURN_PATH}`;
  return page(
    200,
    env.main,
    "Вход с КЕП",
    `<form id="f" method="post" action="${escapeHtml(action)}"><input type="hidden" name="s" value="${s}"><input type="hidden" name="a" value="${a}"><p>Връщаме ви към сайта…</p><noscript><button type="submit">Продължете</button></noscript></form><script>${AUTO_POST}</script>`,
    true,
  );
}

// --------------------------------------------------------------------------- the main site's side

/** Reads the gateway's answer `a`, or undefined (forged, other purpose, expired, malformed). */
export function readAssertion(a: unknown, secret: string, now = Date.now()): TlsAssertion | undefined {
  if (!isToken(a)) return undefined;
  const v = unseal<TlsAssertion>(a, "kep-tls", secret, now);
  if (!v || v.v !== 1 || typeof v.nonce !== "string" || typeof v.ok !== "boolean") return undefined;
  if (v.ok && (typeof v.name !== "string" || typeof v.tsp !== "string")) return undefined;
  return v;
}

/** The gateway URL the browser goes to, with `r` (for the gateway) and `s` (the main site's own). */
export function gatewayUrl(origin: string, nonce: string, s: string, secret: string, now = Date.now()): string {
  const r = seal({ v: 1, nonce } satisfies TlsRequest, "kep-tls-req", secret, TLS_REQUEST_TTL, now);
  return `${origin}/?r=${r}&s=${s}`;
}

// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * The КЕП gateway: a small server on its own subdomain (kep.<site>). All the logic is
 * apps/web/lib/kep-tls.ts `gateway`; this file is the network shell. Runs with Node's own type
 * stripping (Node 24), no build step: kep-gateway/Dockerfile. Two ways to run:
 *
 * - KEP_TLS_HOSTS set (the way it runs): it terminates TLS itself, behind a plain TCP ingress.
 *   The handshake asks for a client certificate with an empty CA list (or, with
 *   KEP_CA_HINTS=trusted-list, the Bulgarian trusted list's CAs), so browsers offer the card's
 *   certificate; the Azure HTTP ingress sends its own fixed list of 200+ foreign CAs and Chrome
 *   offers nothing (docs/runbook-kep-gateway.md). A connection with no certificate is still
 *   accepted: the platform's probe and a cancelled picker get an answer, the sign-in a refusal.
 *   The server certificate comes from Let's Encrypt (acme.ts, http-01 on HTTP_PORT, kept in
 *   KEP_CERT_STORE). Ports: TLS_PORT (8443) and HTTP_PORT (8080, challenges and a redirect).
 * - Otherwise: plain HTTP on PORT behind an ingress that forwards X-Forwarded-Client-Cert.
 *
 * Env: KEP_GATEWAY_SECRET (shared with the main site, not LAWYER_SECRET), KEP_MAIN_ORIGIN (the
 * main site, e.g. https://koigonapisa.bg), KEP_TRUSTED_LIST (path of kep-trusted-list.json).
 * It keeps nothing and logs no certificate, name or number.
 */

import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { createServer as createTlsServer } from "node:https";
import { createSecureContext, type SecureContext, type TLSSocket } from "node:tls";
import { blobStore, dirStore, keepCertificates } from "./acme.ts";
import { clientCaHints, gateway, gatewaySecret, xfccFromPeer, type GatewayEnv } from "../apps/web/lib/kep-tls.ts";
import type { TrustedList } from "../apps/web/lib/kep-cert.ts";

/** The secret: KEP_GATEWAY_SECRET, else the blob `gateway-secret` in KEP_CERT_STORE (so a Container Instances definition holds no secret). */
const secret =
  gatewaySecret() ??
  (process.env.KEP_CERT_STORE
    ? gatewaySecret({ KEP_GATEWAY_SECRET: (await blobStore(process.env.KEP_CERT_STORE).get("gateway-secret").catch(() => undefined))?.trim(), LAWYER_SECRET: process.env.LAWYER_SECRET } as NodeJS.ProcessEnv)
    : undefined);
const main = (() => {
  try {
    const u = new URL(process.env.KEP_MAIN_ORIGIN ?? "");
    return u.protocol === "https:" || process.env.NODE_ENV !== "production" ? u.origin : undefined;
  } catch {
    return undefined;
  }
})();
if (!secret || !main) {
  console.error("kep-gateway: set KEP_GATEWAY_SECRET (32+ characters, not LAWYER_SECRET; or the blob gateway-secret in KEP_CERT_STORE) and KEP_MAIN_ORIGIN (https)");
  process.exit(1);
}
const trusted = JSON.parse(readFileSync(process.env.KEP_TRUSTED_LIST ?? new URL("./kep-trusted-list.json", import.meta.url), "utf8")) as TrustedList;

/** At most 20 sign-ins an hour per address the ingress saw (the last X-Forwarded-For entry). */
const LIMIT = 20;
const WINDOW = 60 * 60 * 1000;
const hits = new Map<string, { n: number; reset: number }>();
function allow(client: string): boolean {
  const t = Date.now();
  if (hits.size > 10_000) for (const [k, v] of hits) if (v.reset <= t) hits.delete(k);
  const h = hits.get(client);
  if (!h || h.reset <= t) {
    hits.set(client, { n: 1, reset: t + WINDOW });
    return true;
  }
  return ++h.n <= LIMIT;
}

const env: GatewayEnv = { secret, main, trusted, allow };

const tlsHosts = (process.env.KEP_TLS_HOSTS ?? "").split(",").map((h) => h.trim().toLowerCase()).filter(Boolean);

async function answer(req: IncomingMessage, res: ServerResponse, xfcc: string | string[] | undefined, client: string): Promise<void> {
  try {
    const out = await gateway({ method: req.method ?? "GET", url: req.url ?? "/", xfcc, client }, env);
    res.writeHead(out.status, out.headers);
    res.end(req.method === "HEAD" ? undefined : out.body);
  } catch {
    // never the error itself: it could carry a certificate's contents
    res.writeHead(500, { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store" });
    res.end("error");
  }
}

function limits(s: ReturnType<typeof createServer>) {
  s.headersTimeout = 10_000;
  s.requestTimeout = 30_000;
  return s;
}

if (!tlsHosts.length) {
  // behind the HTTP ingress: the certificate is in its header
  const server = limits(
    createServer((req, res) => {
      const xff = String(req.headers["x-forwarded-for"] ?? "");
      const client = xff.split(",").map((s) => s.trim()).filter(Boolean).pop() || req.socket.remoteAddress || "unknown";
      void answer(req, res, req.headers["x-forwarded-client-cert"], client);
    }),
  );
  server.listen(Number(process.env.PORT ?? 8080), () => console.log(`kep-gateway: listening, posting to ${main}`));
} else {
  // TLS here: the certificate is the handshake's; every header a client sends about it is ignored
  const hints = process.env.KEP_CA_HINTS === "trusted-list" ? clientCaHints(trusted) : undefined;
  // the usual algorithms only: OpenSSL 3.5+ also lists ML-DSA and SLH-DSA, which older TLS stacks
  // refuse to parse in a CertificateRequest (LibreSSL's curl on macOS: "decode error")
  const sigalgs = "ecdsa_secp256r1_sha256:ecdsa_secp384r1_sha384:ecdsa_secp521r1_sha512:ed25519:rsa_pss_rsae_sha256:rsa_pss_rsae_sha384:rsa_pss_rsae_sha512:rsa_pss_pss_sha256:rsa_pss_pss_sha384:rsa_pss_pss_sha512:rsa_pkcs1_sha256:rsa_pkcs1_sha384:rsa_pkcs1_sha512";
  const contexts = new Map<string, SecureContext>();
  const challenges = new Map<string, string>();
  const dir = process.env.KEP_ACME_DIRECTORY ?? "https://acme-v02.api.letsencrypt.org/directory";
  const store = process.env.KEP_CERT_STORE ? blobStore(process.env.KEP_CERT_STORE) : dirStore(process.env.KEP_CERT_DIR ?? "/tmp/kep-certs");
  const certs = keepCertificates(tlsHosts, { directory: dir, store, challenges, log: (m) => console.log(`kep-gateway: ${m}`) }, (host, c) => {
    contexts.set(host, createSecureContext({ key: c.key, cert: c.cert, ...(hints ? { ca: hints } : {}), minVersion: "TLSv1.2", sigalgs }));
  });

  const server = createTlsServer(
    {
      requestCert: true,
      rejectUnauthorized: false,
      ...(hints ? { ca: hints } : {}),
      minVersion: "TLSv1.2",
      sigalgs,
      SNICallback: (name, cb) => {
        const ctx = contexts.get(name.toLowerCase());
        if (!ctx) certs.kick(name.toLowerCase());
        cb(ctx ? null : new Error("unknown host"), ctx);
      },
    },
    (req, res) => {
      const sock = req.socket as TLSSocket;
      const peer = sock.getPeerCertificate(true);
      const leaf = peer && peer.raw ? new Uint8Array(peer.raw) : undefined;
      const chain: Uint8Array[] = [];
      for (let c = peer?.issuerCertificate; c && c.raw && chain.length < 6; c = c.issuerCertificate === c ? undefined : c.issuerCertificate) chain.push(new Uint8Array(c.raw));
      const xfcc = xfccFromPeer(leaf, chain);
      // the TCP ingress may hide the browser's address: the certificate keys the limit too
      const client = `${sock.remoteAddress ?? "unknown"}|${leaf ? createHash("sha256").update(leaf).digest("hex").slice(0, 16) : "-"}`;
      void answer(req, res, xfcc, client);
    },
  );
  limits(server as unknown as ReturnType<typeof createServer>);
  const fatal = (e: Error) => {
    console.error(`kep-gateway: ${e.message}`);
    process.exit(1);
  };
  server.on("error", fatal);
  server.listen(Number(process.env.TLS_PORT ?? 8443), () => console.log(`kep-gateway: TLS for ${tlsHosts.join(", ")}, CA names: ${hints ? hints.length : "none"}, posting to ${main}`));

  // port 80: Let's Encrypt's challenges, a health check, and a redirect for the rest
  const http = limits(
    createServer((req, res) => {
      const url = new URL(req.url ?? "/", "http://x.invalid");
      const m = /^\/\.well-known\/acme-challenge\/([A-Za-z0-9_-]{1,128})$/.exec(url.pathname);
      const ka = m ? challenges.get(m[1]!) : undefined;
      if (ka) {
        res.writeHead(200, { "Content-Type": "application/octet-stream" });
        return res.end(ka);
      }
      if (url.pathname === "/healthz") {
        res.writeHead(200, { "Content-Type": "application/json", "Cache-Control": "no-store" });
        return res.end(JSON.stringify({ ok: true, certificates: [...contexts.keys()].length }));
      }
      const host = String(req.headers.host ?? "").split(":")[0]!.toLowerCase();
      if (!tlsHosts.includes(host)) {
        res.writeHead(404);
        return res.end();
      }
      res.writeHead(301, { Location: `https://${host}${url.pathname}${url.search}` });
      res.end();
    }),
  );
  http.on("error", fatal);
  http.listen(Number(process.env.HTTP_PORT ?? 8080));
}

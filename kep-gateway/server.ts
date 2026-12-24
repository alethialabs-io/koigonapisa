// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * The КЕП gateway: a small server on its own subdomain (kep.<site>) whose Azure Container Apps
 * ingress requires a client certificate (clientCertificateMode: require) and forwards it in
 * X-Forwarded-Client-Cert. All the logic is apps/web/lib/kep-tls.ts `gateway`; this file is the
 * HTTP shell. Runs with Node's own type stripping (Node 24), no build step: kep-gateway/Dockerfile.
 *
 * Env: KEP_GATEWAY_SECRET (shared with the main site, not LAWYER_SECRET), KEP_MAIN_ORIGIN (the
 * main site, e.g. https://zakon.alethialabs.io), KEP_TRUSTED_LIST (path of
 * kep-trusted-list.json), PORT. It keeps nothing and logs no certificate, name or number.
 */

import { readFileSync } from "node:fs";
import { createServer } from "node:http";
import { gateway, gatewaySecret, type GatewayEnv } from "../apps/web/lib/kep-tls.ts";
import type { TrustedList } from "../apps/web/lib/kep-cert.ts";

const secret = gatewaySecret();
const main = (() => {
  try {
    const u = new URL(process.env.KEP_MAIN_ORIGIN ?? "");
    return u.protocol === "https:" || process.env.NODE_ENV !== "production" ? u.origin : undefined;
  } catch {
    return undefined;
  }
})();
if (!secret || !main) {
  console.error("kep-gateway: set KEP_GATEWAY_SECRET (32+ characters, not LAWYER_SECRET) and KEP_MAIN_ORIGIN (https)");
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

const server = createServer(async (req, res) => {
  try {
    const xff = String(req.headers["x-forwarded-for"] ?? "");
    const client = xff.split(",").map((s) => s.trim()).filter(Boolean).pop() || req.socket.remoteAddress || "unknown";
    const out = await gateway({ method: req.method ?? "GET", url: req.url ?? "/", xfcc: req.headers["x-forwarded-client-cert"], client }, env);
    res.writeHead(out.status, out.headers);
    res.end(req.method === "HEAD" ? undefined : out.body);
  } catch {
    // never the error itself: it could carry a certificate's contents
    res.writeHead(500, { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store" });
    res.end("error");
  }
});
server.headersTimeout = 10_000;
server.requestTimeout = 30_000;
server.listen(Number(process.env.PORT ?? 8080), () => console.log(`kep-gateway: listening, posting to ${main}`));

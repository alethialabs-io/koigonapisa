// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { lawyerSecret, seal } from "@/lib/lawyer-crypto";
import { submitCardKep, type KepState } from "@/lib/lawyer-flow";
import { gatewayOrigin } from "@/lib/kep-tls";
import { readCapped } from "@/lib/safe-fetch";

export const dynamic = "force-dynamic";

/** Two sealed tokens and nothing else. */
const MAX_BODY = 32 * 1024;
/** How long the outcome page can be reloaded. */
const RESULT_TTL = 10 * 60 * 1000;

/**
 * POST {s, a} from the КЕП gateway's page (lib/kep-tls.ts): the card route's step 3. Only from the
 * gateway's origin; only the two sealed tokens count (no header is read, X-Forwarded-Client-Cert
 * least of all). The browser then lands on /za-yuristi/vhod with the outcome, sealed.
 */
export async function POST(req: Request): Promise<Response> {
  const origin = gatewayOrigin();
  const secret = lawyerSecret();
  if (!origin || !secret) return new Response("not configured", { status: 404 });
  if (req.headers.get("origin") !== origin) return new Response("forbidden", { status: 403 });
  if (!(req.headers.get("content-type") ?? "").startsWith("application/x-www-form-urlencoded")) return new Response("bad request", { status: 400 });
  const declared = Number(req.headers.get("content-length"));
  if (Number.isFinite(declared) && declared > MAX_BODY) return new Response("too large", { status: 413 });
  const body = req.body ? await readCapped(new Response(req.body), MAX_BODY) : undefined;
  if (!body) return new Response("too large", { status: 413 });
  const form = new FormData();
  for (const [k, v] of new URLSearchParams(Buffer.from(body).toString("utf8"))) if (k === "s" || k === "a") form.set(k, v);
  const state: KepState = await submitCardKep(form);
  const k = seal(state, "kep-result", secret, RESULT_TTL);
  return new Response(null, { status: 303, headers: { Location: `/za-yuristi/vhod?k=${k}`, "Cache-Control": "no-store", "Referrer-Policy": "no-referrer" } });
}

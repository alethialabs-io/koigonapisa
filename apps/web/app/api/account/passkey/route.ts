// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { z } from "zod";
import { loginPasskey, passkeyOptions, registerPasskey, relyingParty } from "@/lib/accounts";
import { clientIp } from "@/lib/lawyer-flow";
import { createRateLimiter } from "@/lib/review";
import { readCapped } from "@/lib/safe-fetch";

export const dynamic = "force-dynamic";

const MAX_BODY = 16 * 1024;
/** Passkey ceremonies per address: generous for people, small for a script. */
const limiter = createRateLimiter({ limit: 30, windowMs: 10 * 60 * 1000 });

const b64u = z.string().max(8192).regex(/^[A-Za-z0-9_-]*$/);
const Body = z.discriminatedUnion("step", [
  z.object({ step: z.literal("options"), kind: z.enum(["create", "login", "add"]) }),
  z.object({ step: z.literal("create"), kind: z.enum(["create", "add"]), credential: z.object({ id: b64u, clientDataJSON: b64u, attestationObject: b64u }) }),
  z.object({
    step: z.literal("login"),
    credential: z.object({ id: b64u, clientDataJSON: b64u, authenticatorData: b64u, signature: b64u, userHandle: b64u.nullable().optional() }),
  }),
]);

const answer = (data: unknown, status = 200) => Response.json(data, { status, headers: { "Cache-Control": "no-store" } });

/**
 * POST JSON: a passkey ceremony (lib/accounts.ts, lib/webauthn.ts). `options` starts one (the
 * challenge goes into a sealed cookie), `create` / `login` finish it. Same origin only (the
 * Origin header must be the site's: no cross-site request can start or finish one), JSON only,
 * 16 KB, rate-limited per address.
 */
export async function POST(req: Request): Promise<Response> {
  if (req.headers.get("origin") !== relyingParty().origin) return answer({ ok: false, reason: "origin" }, 403);
  if (!(req.headers.get("content-type") ?? "").startsWith("application/json")) return answer({ ok: false, reason: "format" }, 400);
  if (!limiter.check(await clientIp())) return answer({ ok: false, reason: "rate-limited" }, 429);
  const raw = req.body ? await readCapped(new Response(req.body), MAX_BODY) : undefined;
  if (!raw) return answer({ ok: false, reason: "format" }, 413);
  let body: z.infer<typeof Body>;
  try {
    body = Body.parse(JSON.parse(Buffer.from(raw).toString("utf8")));
  } catch {
    return answer({ ok: false, reason: "format" }, 400);
  }
  try {
    if (body.step === "options") return answer(await passkeyOptions(body.kind));
    if (body.step === "create") return answer(await registerPasskey(body.kind, body.credential));
    return answer(await loginPasskey(body.credential));
  } catch {
    return answer({ ok: false, reason: "upstream-error" }, 502);
  }
}

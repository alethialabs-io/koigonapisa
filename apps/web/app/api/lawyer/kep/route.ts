// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { SITE_URL } from "@/lib/format";
import { submitKep, type KepState } from "@/lib/lawyer-flow";
import { KEP_MAX_BYTES } from "@/lib/lawyer-kep";
import { readCapped } from "@/lib/safe-fetch";

export const dynamic = "force-dynamic";

/** The file and the form's few fields: anything larger is refused before it is parsed. */
const MAX_BODY = KEP_MAX_BYTES + 64 * 1024;

const answer = (state: KepState, status = 200) => Response.json(state, { status, headers: { "Cache-Control": "no-store" } });

function sameOrigin(req: Request): boolean {
  const origin = req.headers.get("origin");
  if (!origin) return false;
  let from: string;
  try {
    from = new URL(origin).host;
  } catch {
    return false;
  }
  const hosts = [req.headers.get("x-forwarded-host"), req.headers.get("host"), new URL(SITE_URL).host].filter(Boolean);
  return hosts.includes(from);
}

/**
 * POST multipart {t, file}: the КЕП-signed statement (docs/REVIEW-LAWYERS.md §3). A route, not a
 * server action, so that only this request may carry up to 5 MB; server actions keep Next's
 * 1 MB limit. Same origin only; the body is read with a cap and checked in memory
 * (lib/lawyer-flow.ts `submitKep`).
 */
export async function POST(req: Request): Promise<Response> {
  if (!sameOrigin(req)) return answer({ status: "expired" }, 403);
  const declared = Number(req.headers.get("content-length"));
  if (Number.isFinite(declared) && declared > MAX_BODY) return answer({ status: "refused", reason: "too-large" }, 413);
  const type = req.headers.get("content-type") ?? "";
  if (!type.startsWith("multipart/form-data")) return answer({ status: "refused", reason: "no-file" }, 400);
  const body = req.body ? await readCapped(new Response(req.body), MAX_BODY) : undefined;
  if (!body) return answer({ status: "refused", reason: "too-large" }, 413);
  let form: FormData;
  try {
    form = await new Response(new Blob([body.slice()]), { headers: { "content-type": type } }).formData();
  } catch {
    return answer({ status: "refused", reason: "no-file" }, 400);
  }
  return answer(await submitKep(form));
}

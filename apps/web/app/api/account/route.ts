// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { accountSession, currentAccount, deleteAccount, endSession, relyingParty, removePasskey, setDisplayName } from "@/lib/accounts";
import { AccountOp } from "@/lib/account-ops";
import { accountView } from "@/lib/account-view";
import { DisplayName, forumOn } from "@/lib/forum";
import { clientIp } from "@/lib/lawyer-flow";
import { createRateLimiter } from "@/lib/review";
import { readCapped } from "@/lib/safe-fetch";
import { store } from "@/lib/store";

export const dynamic = "force-dynamic";

const MAX_BODY = 4 * 1024;
const limiter = createRateLimiter({ limit: 60, windowMs: 10 * 60 * 1000 });

const answer = (data: unknown, status = 200) => Response.json(data, { status, headers: { "Cache-Control": "no-store" } });

async function view() {
  return accountView(await accountSession(), await currentAccount(), { configured: Boolean(store()), forum: forumOn() });
}

/**
 * The profile dialog in the top bar (components/account/account-menu.tsx), so pages stay
 * cacheable: no page reads the session cookie for it.
 *
 * GET: who is signed in (lib/account-view.ts). POST JSON `{ op }` (lib/account-ops.ts): sign
 * out, delete the account (with `confirm: true`), set or clear the forum name, remove a passkey.
 * Same origin only, JSON only, 4 KB, rate-limited per address; answers with the new view.
 */
export async function GET(): Promise<Response> {
  return answer(await view());
}

export async function POST(req: Request): Promise<Response> {
  if (req.headers.get("origin") !== relyingParty().origin) return answer({ ok: false, reason: "origin" }, 403);
  if (!(req.headers.get("content-type") ?? "").startsWith("application/json")) return answer({ ok: false, reason: "format" }, 400);
  if (!limiter.check(await clientIp())) return answer({ ok: false, reason: "rate-limited" }, 429);
  const raw = req.body ? await readCapped(new Response(req.body), MAX_BODY) : undefined;
  if (!raw) return answer({ ok: false, reason: "format" }, 413);
  let op: AccountOp;
  try {
    op = AccountOp.parse(JSON.parse(Buffer.from(raw).toString("utf8")));
  } catch {
    return answer({ ok: false, reason: "format" }, 400);
  }
  try {
    if (op.op === "sign-out" || op.op === "delete") {
      if (op.op === "delete") await deleteAccount();
      else await endSession();
      return answer({ ok: true, view: accountView(undefined, undefined, { configured: Boolean(store()), forum: forumOn() }) });
    }
    if (op.op === "drop-passkey") await removePasskey(op.id);
    else {
      const parsed = op.name.trim() ? DisplayName.safeParse(op.name) : undefined;
      if (parsed && !parsed.success) return answer({ ok: false, reason: "name", view: await view() }, 400);
      await setDisplayName(parsed?.data);
    }
  } catch {
    return answer({ ok: false, reason: "upstream-error" }, 502);
  }
  return answer({ ok: true, view: await view() });
}

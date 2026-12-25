// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { SITE_URL } from "@/lib/format";
import { LIMITS, limited } from "@/lib/rate-limit";
import { checkoutParams, parseCheckout, supportEnabled } from "@/lib/support";

export const dynamic = "force-dynamic";

/** POST {plan, amount?} → {url} of a Stripe Checkout page. 404 while donations are off, 503 until the key is configured. */
export const POST = limited(LIMITS.checkout, async (req: Request) => {
  if (!supportEnabled()) return Response.json({ error: "not-found" }, { status: 404 });
  const key = process.env.STRIPE_SECRET_KEY;
  if (!key) return Response.json({ error: "not-configured" }, { status: 503 });
  const parsed = parseCheckout(await req.json().catch(() => null));
  if (!parsed.ok) return Response.json({ error: parsed.error }, { status: 400 });
  const r = await fetch("https://api.stripe.com/v1/checkout/sessions", {
    method: "POST",
    headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/x-www-form-urlencoded" },
    body: checkoutParams(parsed, SITE_URL),
  });
  const body = (await r.json().catch(() => ({}))) as { url?: string };
  if (!r.ok || !body.url) return Response.json({ error: "stripe" }, { status: 502 });
  return Response.json({ url: body.url });
});

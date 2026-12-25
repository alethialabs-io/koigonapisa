// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Support through the Alethia Labs Stripe account (#101). Stripe Checkout does the payment,
 * receipts and invoices; we keep no card data and no database. Supporters who agree to be
 * named are read back from Stripe's own checkout sessions.
 *
 * The secret is STRIPE_SECRET_KEY (a restricted key: Checkout Sessions read and write is
 * enough), a container-app secret, never in the repo. Without it the page shows the tiers
 * and says payments are not open yet.
 *
 * Donations are off (25.12.2026): the site is Borislav Borisov's, and money must not go to
 * Alethia Labs. Everything here stays, behind one server-side switch, SUPPORT_ENABLED=1; with
 * it unset the page, the checkout API and every link to them are gone, whatever the key.
 */

/** Whether donations are on: only when SUPPORT_ENABLED is "1"; off by default. */
export const supportEnabled = () => process.env.SUPPORT_ENABLED === "1";

export type Plan = "once" | "monthly" | "supporter" | "sponsor" | "principal";

export const SUGGESTED_EUR = [10, 25, 50] as const;
export const MIN_EUR = 2;
export const MAX_EUR = 10_000;

/** Organisation tiers: fixed amounts in euro, and whether they renew yearly. */
export const TIERS = {
  supporter: { eur: 500, yearly: false },
  sponsor: { eur: 2_500, yearly: true },
  principal: { eur: 10_000, yearly: true },
} as const;

export interface CheckoutRequest {
  plan: Plan;
  /** Whole euros; only for "once" and "monthly". */
  amount?: number;
}

export type Parsed = { ok: true; plan: Plan; cents: number } | { ok: false; error: "plan" | "amount" };

export function parseCheckout(input: unknown): Parsed {
  const o = (input ?? {}) as Record<string, unknown>;
  const plan = o.plan;
  // Organisation tiers are services (logo, priority, reports): sold by contract and a ЗДДС
  // invoice, not through Checkout (#104). Checkout takes only voluntary support.
  if (plan === "supporter" || plan === "sponsor" || plan === "principal") return { ok: false, error: "plan" };
  if (plan !== "once" && plan !== "monthly") return { ok: false, error: "plan" };
  const raw = typeof o.amount === "string" ? Number(o.amount.replace(",", ".")) : o.amount;
  if (typeof raw !== "number" || !Number.isFinite(raw)) return { ok: false, error: "amount" };
  const cents = Math.round(raw * 100);
  if (cents < MIN_EUR * 100 || cents > MAX_EUR * 100) return { ok: false, error: "amount" };
  return { ok: true, plan, cents };
}

const PRODUCT: Record<Plan, string> = {
  once: "Подкрепа за koigonapisa.bg",
  monthly: "Месечна подкрепа за koigonapisa.bg",
  supporter: "koigonapisa.bg · Поддръжник",
  sponsor: "koigonapisa.bg · Спонсор (годишно)",
  principal: "koigonapisa.bg · Основен спонсор (годишно)",
};

const recurring = (plan: Plan): "month" | "year" | null =>
  plan === "monthly" ? "month" : plan === "sponsor" || plan === "principal" ? "year" : null;

/** The form body for POST /v1/checkout/sessions. */
export function checkoutParams(p: { plan: Plan; cents: number }, site: string): URLSearchParams {
  const f = new URLSearchParams();
  const every = recurring(p.plan);
  f.set("mode", every ? "subscription" : "payment");
  f.set("locale", "bg");
  f.set("success_url", `${site}/podkrepa/blagodarim`);
  f.set("cancel_url", `${site}/podkrepa`);
  f.set("line_items[0][quantity]", "1");
  f.set("line_items[0][price_data][currency]", "eur");
  f.set("line_items[0][price_data][unit_amount]", String(p.cents));
  f.set("line_items[0][price_data][product_data][name]", PRODUCT[p.plan]);
  // A gift: nothing is supplied in return, so it is not a supply under ЗДДС чл. 2 (#104).
  f.set("line_items[0][price_data][product_data][description]", "Доброволна подкрепа без насрещна услуга за koigonapisa.bg, проект с отворен код на Борислав Борисов.");
  if (every) f.set("line_items[0][price_data][recurring][interval]", every);
  f.set("metadata[project]", "koigonapisa");
  f.set("metadata[plan]", p.plan);
  if (every) {
    f.set("subscription_data[metadata][project]", "koigonapisa");
    f.set("subscription_data[metadata][plan]", p.plan);
  } else {
    // A receipt, not an invoice: a gift is not invoiced (#104).
    f.set("submit_type", "pay");
  }
  // The name to thank, and the consent to show it. Both optional; default is not shown.
  f.set("custom_fields[0][key]", "public_name");
  f.set("custom_fields[0][type]", "text");
  f.set("custom_fields[0][optional]", "true");
  f.set("custom_fields[0][label][type]", "custom");
  f.set("custom_fields[0][label][custom]", "Име или организация за благодарност");
  f.set("custom_fields[1][key]", "show_name");
  f.set("custom_fields[1][type]", "dropdown");
  f.set("custom_fields[1][optional]", "true");
  f.set("custom_fields[1][label][type]", "custom");
  f.set("custom_fields[1][label][custom]", "Да покажем ли името на сайта?");
  f.set("custom_fields[1][dropdown][options][0][label]", "Не");
  f.set("custom_fields[1][dropdown][options][0][value]", "no");
  f.set("custom_fields[1][dropdown][options][1][label]", "Да");
  f.set("custom_fields[1][dropdown][options][1][value]", "yes");
  return f;
}

interface StripeSession {
  status?: string;
  payment_status?: string;
  created: number;
  metadata?: Record<string, string>;
  custom_fields?: { key: string; text?: { value: string | null }; dropdown?: { value: string | null } }[];
}

export interface Supporter {
  name: string;
  plan: Plan;
}

/** Completed koigonapisa sessions whose payer chose "Да": newest first, one entry per name. */
export function supportersFrom(sessions: StripeSession[]): Supporter[] {
  const seen = new Set<string>();
  const out: Supporter[] = [];
  for (const s of [...sessions].sort((a, b) => b.created - a.created)) {
    if (s.metadata?.project !== "koigonapisa" || s.status !== "complete" || s.payment_status === "unpaid") continue;
    const f = new Map((s.custom_fields ?? []).map((c) => [c.key, c]));
    if (f.get("show_name")?.dropdown?.value !== "yes") continue;
    const name = (f.get("public_name")?.text?.value ?? "").replace(/\s+/g, " ").trim().slice(0, 80);
    if (!name || seen.has(name.toLowerCase())) continue;
    seen.add(name.toLowerCase());
    out.push({ name, plan: (s.metadata?.plan as Plan) ?? "once" });
  }
  return out;
}

export const stripeReady = () => supportEnabled() && Boolean(process.env.STRIPE_SECRET_KEY);

export async function loadSupporters(): Promise<Supporter[]> {
  const key = process.env.STRIPE_SECRET_KEY;
  if (!key || !supportEnabled()) return [];
  try {
    const r = await fetch("https://api.stripe.com/v1/checkout/sessions?limit=100&status=complete", {
      headers: { Authorization: `Bearer ${key}` },
      next: { revalidate: 3600 },
    });
    if (!r.ok) return [];
    return supportersFrom(((await r.json()) as { data: StripeSession[] }).data);
  } catch {
    return [];
  }
}

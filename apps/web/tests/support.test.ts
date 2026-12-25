// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { afterEach, describe, expect, it, vi } from "vitest";
import { places } from "@/lib/nav";
import { checkoutParams, loadSupporters, parseCheckout, stripeReady, supportEnabled, supportersFrom } from "@/lib/support";

describe("donations switch (SUPPORT_ENABLED)", () => {
  afterEach(() => vi.unstubAllEnvs());

  it("is off by default, even with the Stripe key set: no link, no supporters, checkout is 404", async () => {
    vi.stubEnv("SUPPORT_ENABLED", "");
    vi.stubEnv("STRIPE_SECRET_KEY", "rk_test_x");
    expect(supportEnabled()).toBe(false);
    expect(stripeReady()).toBe(false);
    expect(places().map((p) => p.href)).not.toContain("/podkrepa");
    expect(await loadSupporters()).toEqual([]);
    const { POST } = await import("@/app/api/support/checkout/route");
    const r = await POST(new Request("http://x/api/support/checkout", { method: "POST", body: JSON.stringify({ plan: "once", amount: 25 }) }));
    expect(r.status).toBe(404);
  });

  it("turns on only with SUPPORT_ENABLED=1", () => {
    vi.stubEnv("SUPPORT_ENABLED", "true");
    expect(supportEnabled()).toBe(false);
    vi.stubEnv("SUPPORT_ENABLED", "1");
    vi.stubEnv("STRIPE_SECRET_KEY", "rk_test_x");
    expect(supportEnabled()).toBe(true);
    expect(stripeReady()).toBe(true);
    expect(places().map((p) => p.href)).toContain("/podkrepa");
  });
});

describe("support checkout", () => {
  it("accepts any amount in range; organisation tiers are not sold through Checkout (#104)", () => {
    expect(parseCheckout({ plan: "once", amount: 25 })).toEqual({ ok: true, plan: "once", cents: 2500 });
    expect(parseCheckout({ plan: "monthly", amount: "7,50" })).toEqual({ ok: true, plan: "monthly", cents: 750 });
    expect(parseCheckout({ plan: "sponsor", amount: 1 })).toEqual({ ok: false, error: "plan" });
    expect(parseCheckout({ plan: "supporter" })).toEqual({ ok: false, error: "plan" });
    expect(parseCheckout({ plan: "once", amount: 1 })).toEqual({ ok: false, error: "amount" });
    expect(parseCheckout({ plan: "once", amount: 1e9 })).toEqual({ ok: false, error: "amount" });
    expect(parseCheckout({ plan: "once", amount: "abc" })).toEqual({ ok: false, error: "amount" });
    expect(parseCheckout({ plan: "free" })).toEqual({ ok: false, error: "plan" });
  });

  it("one-off is a payment with a receipt, monthly is a subscription", () => {
    const once = checkoutParams({ plan: "once", cents: 2500 }, "https://s");
    expect(once.get("mode")).toBe("payment");
    expect(once.get("line_items[0][price_data][unit_amount]")).toBe("2500");
    expect(once.get("invoice_creation[enabled]")).toBeNull();
    expect(once.get("tax_id_collection[enabled]")).toBeNull();
    expect(once.get("line_items[0][price_data][recurring][interval]")).toBeNull();
    const yearly = checkoutParams({ plan: "principal", cents: 1_000_000 }, "https://s");
    expect(yearly.get("mode")).toBe("subscription");
    expect(yearly.get("line_items[0][price_data][recurring][interval]")).toBe("year");
    expect(checkoutParams({ plan: "monthly", cents: 500 }, "https://s").get("line_items[0][price_data][recurring][interval]")).toBe("month");
  });

  it("names only completed koigonapisa payers who said yes, once each", () => {
    const s = (name: string, show: string, extra: object = {}) => ({
      created: 1,
      status: "complete",
      payment_status: "paid",
      metadata: { project: "koigonapisa", plan: "once" },
      custom_fields: [
        { key: "public_name", text: { value: name } },
        { key: "show_name", dropdown: { value: show } },
      ],
      ...extra,
    });
    expect(
      supportersFrom([
        s("Мария", "yes"),
        s("мария", "yes"),
        s("Скрит", "no"),
        s("Друг проект", "yes", { metadata: { project: "other" } }),
        s("Неплатено", "yes", { status: "open" }),
      ]).map((x) => x.name),
    ).toEqual(["Мария"]);
  });
});

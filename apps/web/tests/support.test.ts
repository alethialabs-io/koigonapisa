// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { checkoutParams, parseCheckout, supportersFrom } from "@/lib/support";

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

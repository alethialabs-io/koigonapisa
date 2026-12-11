// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { useState } from "react";
import { MAX_EUR, MIN_EUR, SUGGESTED_EUR, type Plan } from "@/lib/support";

export interface SupportLabels {
  once: string;
  monthly: string;
  amount: string;
  other: string;
  give: string;
  giveMonthly: string;
  busy: string;
  errorAmount: string;
  errorStripe: string;
  closed: string;
  choose: string;
}

async function startCheckout(plan: Plan, amount?: number): Promise<"amount" | "stripe" | null> {
  const r = await fetch("/api/support/checkout", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ plan, amount }),
  });
  const body = (await r.json().catch(() => ({}))) as { url?: string; error?: string };
  if (r.ok && body.url) {
    window.location.assign(body.url);
    return null;
  }
  return body.error === "amount" ? "amount" : "stripe";
}

/** Individuals: any amount, once or monthly, with three suggestions. */
export function SupportForm({ labels, open }: { labels: SupportLabels; open: boolean }) {
  const [plan, setPlan] = useState<"once" | "monthly">("once");
  const [amount, setAmount] = useState<string>("25");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<"amount" | "stripe" | null>(null);
  const value = Number(amount.replace(",", "."));
  const valid = Number.isFinite(value) && value >= MIN_EUR && value <= MAX_EUR;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!valid || !open) return setError(valid ? "stripe" : "amount");
    setBusy(true);
    setError(await startCheckout(plan, value));
    setBusy(false);
  };

  return (
    <form onSubmit={submit} className="mc-panel p-6" aria-describedby={error ? "support-error" : undefined}>
      <fieldset>
        <legend className="sr-only">{labels.choose}</legend>
        <div role="radiogroup" className="inline-flex rounded-[var(--radius-sm)] border border-border p-0.5">
          {(["once", "monthly"] as const).map((p) => (
            <label
              key={p}
              className={`cursor-pointer rounded-[calc(var(--radius-sm)-2px)] px-3.5 py-1.5 text-[13px] ${plan === p ? "bg-[var(--ink)] text-background" : "text-text-secondary hover:text-text-primary"}`}
            >
              <input type="radio" name="plan" value={p} checked={plan === p} onChange={() => setPlan(p)} className="sr-only" />
              {labels[p]}
            </label>
          ))}
        </div>
      </fieldset>

      <div className="mt-5 flex flex-wrap gap-2">
        {SUGGESTED_EUR.map((a) => (
          <button
            key={a}
            type="button"
            aria-pressed={amount === String(a)}
            onClick={() => {
              setAmount(String(a));
              setError(null);
            }}
            className={`h-11 min-w-20 rounded-[var(--radius-sm)] border px-4 font-mono text-[15px] tabular ${amount === String(a) ? "border-[var(--ink)] bg-surface-muted text-text-primary" : "border-border text-text-secondary hover:border-border-strong"}`}
          >
            {a} €
          </button>
        ))}
        <label className="flex h-11 items-center gap-2 rounded-[var(--radius-sm)] border border-border px-3 focus-within:border-[var(--ink)]">
          <span className="text-[13px] text-text-tertiary">{labels.other}</span>
          <input
            inputMode="decimal"
            value={amount}
            onChange={(e) => {
              setAmount(e.target.value.replace(/[^\d.,]/g, ""));
              setError(null);
            }}
            aria-label={labels.amount}
            aria-invalid={!valid}
            className="w-20 bg-transparent text-right font-mono text-[15px] tabular outline-none"
          />
          <span className="font-mono text-[15px] text-text-tertiary">€</span>
        </label>
      </div>

      <button
        type="submit"
        disabled={busy || !open}
        className="vx-clamp mt-6 inline-flex h-11 items-center bg-[var(--ink)] px-5 text-[14px] font-medium text-background disabled:opacity-50"
      >
        {busy ? labels.busy : (plan === "monthly" ? labels.giveMonthly : labels.give).replace("{amount}", valid ? `${value} €` : "…")}
      </button>
      {!open ? <p className="mt-3 text-[13px] text-text-secondary">{labels.closed}</p> : null}
      {error ? (
        <p id="support-error" role="alert" className="mt-3 text-[13px] text-text-primary">
          {error === "amount" ? labels.errorAmount.replace("{min}", String(MIN_EUR)).replace("{max}", String(MAX_EUR)) : labels.errorStripe}
        </p>
      ) : null}
    </form>
  );
}

/** One organisation tier's button. */
export function TierButton({ plan, label, busyLabel, errorLabel, open }: { plan: Plan; label: string; busyLabel: string; errorLabel: string; open: boolean }) {
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  return (
    <div>
      <button
        type="button"
        disabled={busy || !open}
        onClick={async () => {
          setBusy(true);
          setFailed((await startCheckout(plan)) !== null);
          setBusy(false);
        }}
        className="vx-clamp inline-flex h-10 items-center border border-[var(--ink)] px-4 text-[13px] font-medium hover:bg-surface-muted disabled:opacity-50"
      >
        {busy ? busyLabel : label}
      </button>
      {failed ? <p role="alert" className="mt-2 text-[12px]">{errorLabel}</p> : null}
    </div>
  );
}

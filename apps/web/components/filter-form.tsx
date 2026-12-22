// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { useRouter } from "next/navigation";
import { useTransition, type FormEvent, type ReactNode } from "react";

/** The form's values as the site writes a query: several values of one name comma-separated. */
export function formQuery(form: HTMLFormElement): string {
  const values = new Map<string, string[]>();
  for (const [k, v] of new FormData(form)) {
    if (typeof v !== "string" || !v.trim()) continue;
    values.set(k, [...(values.get(k) ?? []), v.trim()]);
  }
  const q = new URLSearchParams();
  for (const [k, vs] of values) q.set(k, [...new Set(vs)].join(","));
  return q.toString().replace(/%2C/g, ",");
}

/**
 * A GET form for a list's filters (docs/DESIGN.md „List page“). Without JavaScript it submits as it
 * is (repeated parameters, which the pages read too). With it: a select applies at once, the text
 * field on Enter and a multi-select when its panel closes, through the router (no full reload),
 * leaving empty parameters out and returning to page 1.
 */
export function FilterForm({ action, label, className = "", children }: { action: string; label: string; className?: string; children: ReactNode }) {
  const router = useRouter();
  const [pending, start] = useTransition();
  const go = (form: HTMLFormElement) => {
    const s = formQuery(form);
    start(() => router.push(s ? `${action}?${s}` : action, { scroll: false }));
  };
  const onSubmit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    go(e.currentTarget);
  };
  const onChange = (e: FormEvent<HTMLFormElement>) => {
    if (e.target instanceof HTMLSelectElement) go(e.currentTarget);
  };
  return (
    <form
      action={action}
      method="get"
      aria-label={label}
      aria-busy={pending}
      onSubmit={onSubmit}
      onChange={onChange}
      className={`flex flex-wrap items-center gap-2 transition-opacity ${pending ? "opacity-60" : ""} ${className}`}
    >
      {children}
    </form>
  );
}

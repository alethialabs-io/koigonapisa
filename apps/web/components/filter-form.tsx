// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { useRouter } from "next/navigation";
import { useTransition, type FormEvent, type ReactNode } from "react";

/**
 * A GET form for a list's filters. Without JavaScript it submits as it is; with it, a select applies
 * at once and the text field on Enter, through the router (no full reload), leaving empty parameters
 * out of the URL and returning to page 1.
 */
export function FilterForm({ action, label, className = "", children }: { action: string; label: string; className?: string; children: ReactNode }) {
  const router = useRouter();
  const [pending, start] = useTransition();
  const go = (form: HTMLFormElement) => {
    const q = new URLSearchParams();
    for (const [k, v] of new FormData(form)) if (typeof v === "string" && v.trim()) q.set(k, v.trim());
    const s = q.toString();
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

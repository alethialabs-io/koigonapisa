// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

/**
 * One rule: a fragment equal to `hash` (with `value`), or starting with it (the rest is the value),
 * becomes `?param=value`.
 */
export interface HashRule {
  hash: string;
  param: string;
  value?: string;
}

/** The query a fragment stands for under the rules, or null. Pure, for the tests. */
export function hashQuery(fragment: string, rules: HashRule[]): Record<string, string> | null {
  for (const r of rules) {
    if (r.value !== undefined ? fragment === r.hash : fragment.startsWith(r.hash) && fragment.length > r.hash.length) {
      return { [r.param]: r.value ?? fragment.slice(r.hash.length) };
    }
  }
  return null;
}

/**
 * Old links to a section of a page (`/komisii#k-<id>`, `/pokritie#deliberate`) now name a filter or
 * a view. A fragment never reaches the server, so the browser does this one redirect
 * (docs/DESIGN.md „Redirects“).
 */
export function HashToQuery({ rules, path }: { rules: HashRule[]; path: string }) {
  const router = useRouter();
  useEffect(() => {
    const q = hashQuery(decodeURIComponent(window.location.hash.slice(1)), rules);
    if (!q || window.location.search) return;
    router.replace(`${path}?${new URLSearchParams(q)}`);
  }, [rules, path, router]);
  return null;
}

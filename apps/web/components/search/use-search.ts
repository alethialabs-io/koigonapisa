// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { useEffect, useState } from "react";
import type { EngineResult } from "@/lib/search-engine";

/** What /api/v1/search?mode=instant answers (lib/search-engine.ts, with urls). */
export type InstantResult = EngineResult & { limit: number; offset: number };

const cache = new Map<string, InstantResult>();
const DEBOUNCE_MS = 120;

/** Results as you type: debounced, the request before cancelled, answers kept for the session. */
export function useInstantSearch(q: string): { result: InstantResult | null; loading: boolean } {
  const key = q.replace(/^\s+/, "").slice(0, 200);
  const [state, setState] = useState<{ key: string; result: InstantResult | null }>({ key: "", result: null });
  const cached = cache.get(key);

  useEffect(() => {
    if (!key.trim() || cache.has(key)) return;
    const ctl = new AbortController();
    const timer = setTimeout(() => {
      fetch(`/api/v1/search?${new URLSearchParams({ q: key, mode: "instant", limit: "5" })}`, { signal: ctl.signal })
        .then((r) => (r.ok ? (r.json() as Promise<InstantResult>) : null))
        .then((r) => {
          if (!r) return;
          if (cache.size > 100) cache.delete(cache.keys().next().value!);
          cache.set(key, r);
          setState({ key, result: r });
        })
        .catch(() => {});
    }, DEBOUNCE_MS);
    return () => {
      clearTimeout(timer);
      ctl.abort();
    };
  }, [key]);

  if (!key.trim()) return { result: null, loading: false };
  if (cached) return { result: cached, loading: false };
  // Keep the last answer on screen while the next one loads, so the list does not flicker.
  return { result: state.result, loading: state.key !== key };
}

const RECENT_KEY = "koigonapisa:recent-searches";
const RECENT_MAX = 6;

/** Recent searches, kept in this browser only. */
export function recentSearches(): string[] {
  try {
    const v = JSON.parse(localStorage.getItem(RECENT_KEY) ?? "[]") as unknown;
    return Array.isArray(v) ? v.filter((x): x is string => typeof x === "string").slice(0, RECENT_MAX) : [];
  } catch {
    return [];
  }
}

export function rememberSearch(q: string): void {
  const t = q.trim().replace(/\s+/g, " ");
  if (!t) return;
  try {
    const next = [t, ...recentSearches().filter((x) => x.toLocaleLowerCase("bg") !== t.toLocaleLowerCase("bg"))].slice(0, RECENT_MAX);
    localStorage.setItem(RECENT_KEY, JSON.stringify(next));
  } catch {
    // storage full or disabled: nothing to remember
  }
}

export function clearRecentSearches(): void {
  try {
    localStorage.removeItem(RECENT_KEY);
  } catch {
    // ignore
  }
}

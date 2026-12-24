// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { useMemo, useState, type KeyboardEvent } from "react";
import { optionsOf, searchHref, type Say, type SearchOption } from "./search-options";
import { clearRecentSearches, recentSearches, rememberSearch, useInstantSearch, type InstantResult } from "./use-search";

export interface SearchBox {
  q: string;
  setQ: (q: string) => void;
  items: SearchOption[];
  active: number;
  setActive: (i: number) => void;
  result: InstantResult | null;
  loading: boolean;
  /** Choose an option: go to it, or put a recent search back into the field. */
  pick: (item: SearchOption | undefined) => void;
  /** Enter with no option chosen: the results page. */
  submit: () => void;
  onKeyDown: (e: KeyboardEvent<HTMLInputElement>) => void;
  clearRecent: () => void;
  t: Say;
}

/**
 * The state of a search field with instant results (components/search): the options, the active
 * one, the keyboard (↑/↓ move, Enter opens, Esc clears or closes) and the recent searches.
 * `extra` adds options of the caller's own (the palette's pages) for a query. With `eager`, the
 * first option is active as soon as there are options (the palette); otherwise only when the query
 * clearly names one thing (an exact citation or an abbreviation), so Enter on words opens the
 * results page.
 */
export function useSearchBox({ extra, eager, onGo }: { extra?: (q: string) => SearchOption[]; eager?: boolean; onGo?: () => void }): SearchBox {
  const router = useRouter();
  const t = useTranslations("nav.palette") as unknown as Say;
  const tier = useTranslations("tier") as unknown as (k: string) => string;
  const [q, setQRaw] = useState("");
  const [recent, setRecent] = useState<string[]>(() => (typeof window === "undefined" ? [] : recentSearches()));
  const { result, loading } = useInstantSearch(q);

  const items = useMemo<SearchOption[]>(() => {
    const typed = q.trim();
    if (!typed) {
      const rec: SearchOption[] = recent.map((r) => ({ id: `r:${r}`, group: "recent", label: r, fill: r }));
      return [...rec, ...(extra?.("") ?? [])];
    }
    const own = extra?.(typed) ?? [];
    const found = optionsOf(result, typed, t, tier);
    const all = found.pop();
    return [...found, ...own, ...(all ? [all] : [{ id: "all", group: "all" as const, label: t("text", { q: typed }), href: searchHref(typed) }])];
  }, [q, result, recent, extra, t, tier]);

  // The active option: the one moved to for this answer, else the default for it (it follows the
  // answer, not every keystroke).
  const answer = `${q.trim()}\u0000${result?.query ?? ""}`;
  const [moved, setMoved] = useState<{ answer: string; i: number } | null>(null);
  const fallback = !q.trim() ? (eager && items.length ? 0 : -1) : eager || (result?.top && result.query === q.trim()) ? 0 : -1;
  const active = moved && moved.answer === answer ? Math.min(moved.i, items.length - 1) : Math.min(fallback, items.length - 1);
  const setActive = (i: number | ((i: number) => number)) => setMoved({ answer, i: typeof i === "function" ? i(active) : i });

  const go = (href: string) => {
    rememberSearch(q);
    onGo?.();
    router.push(href);
  };

  const pick = (item: SearchOption | undefined) => {
    if (!item) return;
    if (item.fill !== undefined) {
      setQRaw(item.fill);
      return;
    }
    if (item.href) go(item.href);
  };

  const submit = () => {
    if (q.trim()) go(searchHref(q));
  };

  const onKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActive((i) => (items.length ? (i + 1) % items.length : -1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActive((i) => (items.length ? (i <= 0 ? items.length - 1 : i - 1) : -1));
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (active >= 0 && items[active]) pick(items[active]);
      else submit();
    }
  };

  return {
    q,
    setQ: (v) => setQRaw(v),
    items,
    active,
    setActive,
    result,
    loading,
    pick,
    submit,
    onKeyDown,
    clearRecent: () => {
      clearRecentSearches();
      setRecent([]);
    },
    t,
  };
}

// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { createContext, Suspense, useCallback, useContext, type ComponentProps, type ReactNode } from "react";
import { Link } from "@/i18n/navigation";
import { resolveDay } from "@/lib/legal/timeline";

interface DayState {
  day: string;
  asOf: string;
  /** The page is drawn on the server for its day: a new day is a navigation, not a URL edit. */
  server?: boolean;
}

const DayContext = createContext<DayState>({ day: "", asOf: "" });

function DayFromUrl({ asOf, children }: { asOf: string; children: ReactNode }) {
  const params = useSearchParams();
  // `?day=` is accepted too, for links written in English (/labirint?from=…&day=…).
  const day = resolveDay(params.get("den") ?? params.get("day"), asOf);
  return <DayContext.Provider value={{ day, asOf }}>{children}</DayContext.Provider>;
}

/**
 * Provides the `?den=` day to its subtree. A page drawn on the server for its day passes the day:
 * it is the day, and a new one is a navigation. Otherwise the page stays statically generated: the
 * prerendered HTML is the fallback, rendered at the dataset's evaluation date, and in the browser
 * the day is read from the URL (which renders the subtree again in the browser).
 */
export function DayScope({ asOf, day, children }: { asOf: string; /** Set when the server drew the page for this day. */ day?: string; children: ReactNode }) {
  // No useSearchParams here: in a cached page it would hand the whole subtree to the browser to draw.
  if (day !== undefined) return <DayContext.Provider value={{ day, asOf, server: true }}>{children}</DayContext.Provider>;
  return (
    <Suspense fallback={<DayContext.Provider value={{ day: asOf, asOf }}>{children}</DayContext.Provider>}>
      <DayFromUrl asOf={asOf}>{children}</DayFromUrl>
    </Suspense>
  );
}

export function useDay(): DayState & { setDay: (day: string) => void } {
  const state = useContext(DayContext);
  const router = useRouter();
  const setDay = useCallback(
    (day: string) => {
      const url = new URL(window.location.href);
      url.searchParams.delete("day");
      if (day === state.asOf) url.searchParams.delete("den");
      else url.searchParams.set("den", day);
      // A page drawn on the server for its day asks the server again; elsewhere native history
      // calls sync with the App Router's useSearchParams, with no server round trip.
      if (state.server) router.replace(`${url.pathname}${url.search}${url.hash}`, { scroll: false });
      else window.history.replaceState(null, "", url);
    },
    [state.asOf, state.server, router],
  );
  return { ...state, setDay };
}

/** A localized link that carries the selected day along. */
export function DayLink({ href, ...props }: Omit<ComponentProps<typeof Link>, "href"> & { href: string }) {
  const { day, asOf } = useContext(DayContext);
  const target = day && day !== asOf && !href.includes("?") ? { pathname: href, query: { den: day } } : href;
  return <Link href={target} {...props} />;
}

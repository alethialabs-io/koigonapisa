// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { AlertCircle, Clock, CornerDownLeft, FileText, Hash, Search, SquareArrowOutUpRight, TextSearch } from "lucide-react";
import type { ReactNode } from "react";
import type { InstantResult } from "./use-search";

/** A message lookup: next-intl's `t` for nav.palette. */
export type Say = (key: string, values?: Record<string, string>) => string;

export type OptionGroup = "recent" | "provisions" | "acts" | "findings" | "texts" | "pages" | "all";

export interface SearchOption {
  id: string;
  group: OptionGroup;
  label: string;
  detail?: string;
  /** `[start, end)` of matched words in `detail`. */
  marks?: [number, number][];
  badge?: string;
  /** Where choosing it goes; without one, choosing it puts `fill` into the field. */
  href?: string;
  fill?: string;
}

/** Text with its matched words marked (a grayscale highlight: weight and a sunken fill). */
export function Marked({ text, marks }: { text: string; marks?: [number, number][] }): ReactNode {
  if (!marks?.length) return text;
  const out: ReactNode[] = [];
  let at = 0;
  for (const [a, b] of marks) {
    if (a < at) continue;
    if (a > at) out.push(text.slice(at, a));
    out.push(
      <mark key={a} className="rounded-[2px] bg-surface-sunken px-px font-medium text-text-primary">
        {text.slice(a, b)}
      </mark>,
    );
    at = b;
  }
  out.push(text.slice(at));
  return out;
}

export const searchHref = (q: string) => `/tarsene?${new URLSearchParams({ q: q.trim() })}`;

/** The options for an instant result, grouped and in the order they are shown. */
export function optionsOf(r: InstantResult | null, q: string, t: Say, tier: (k: string) => string): SearchOption[] {
  const out: SearchOption[] = [];
  if (!r) return out;
  for (const p of r.provisions) {
    const isJump = r.jump && p.slug === r.jump.slug && p.act === r.jump.act;
    out.push({ id: `p:${p.act}/${p.slug}`, group: "provisions", label: isJump ? r.jump!.label : `${p.short}, ${p.label}`, detail: p.heading ?? p.text, href: `/akt/${p.act}/${p.slug}` });
  }
  if (r.jump && !r.provisions.length) out.push({ id: "jump", group: "provisions", label: r.jump.label, detail: r.jump.heading, href: `/akt/${r.jump.act}/${r.jump.slug}` });
  for (const a of r.acts) out.push({ id: `a:${a.slug}`, group: "acts", label: a.short, detail: a.title, href: `/akt/${a.slug}`, ...(a.automatic ? { badge: t("automatic") } : {}) });
  for (const f of r.findings) out.push({ id: `f:${f.id}`, group: "findings", label: f.label, badge: tier(f.tier), href: `/nahodka/${f.id}` });
  for (const h of r.hits) out.push({ id: `h:${h.act}/${h.slug}`, group: "texts", label: `${h.short}, ${h.label}`, detail: h.snippet, marks: h.marks, href: `/akt/${h.act}/${h.slug}`, ...(h.historic ? { badge: t("historic") } : {}) });
  if (q.trim()) out.push({ id: "all", group: "all", label: t("text", { q: q.trim() }), detail: r.total ? String(r.total) : undefined, href: searchHref(q) });
  return out;
}

const ICON: Record<OptionGroup, typeof FileText> = {
  recent: Clock,
  provisions: Hash,
  acts: FileText,
  findings: AlertCircle,
  texts: TextSearch,
  pages: SquareArrowOutUpRight,
  all: Search,
};

const ORDER: OptionGroup[] = ["recent", "provisions", "acts", "findings", "texts", "pages", "all"];

/**
 * The listbox of options under a search field (the palette, the home search). Rows are
 * `role="option"` with ids `${idPrefix}-${i}`; the field owns focus and points at the active row
 * with aria-activedescendant.
 */
export function OptionList({
  id,
  items,
  active,
  onPick,
  onHover,
  heading,
  action,
}: {
  id: string;
  items: SearchOption[];
  active: number;
  onPick: (item: SearchOption) => void;
  onHover: (i: number) => void;
  heading: (g: OptionGroup) => string;
  /** Something at the right of a group's heading (the recent searches' „Изчистете“). */
  action?: (g: OptionGroup) => ReactNode;
}) {
  return (
    <>
      {ORDER.map((g) => {
        const mine = items.map((it, i) => [it, i] as const).filter(([it]) => it.group === g);
        if (!mine.length) return null;
        const title = heading(g);
        return (
          <li key={g} role="presentation">
            {title ? (
              <div className="flex items-center justify-between px-2 pt-2 pb-1">
                <p className="t-meta text-text-tertiary">{title}</p>
                {action?.(g)}
              </div>
            ) : (
              <div className="my-1 border-t border-border-faint" />
            )}
            <ul role="group" aria-label={title || undefined}>
              {mine.map(([it, i]) => {
                const Icon = ICON[g];
                const long = g === "texts" || (g === "provisions" && !!it.detail && it.detail.length > 60);
                return (
                  <li
                    key={it.id}
                    id={`${id}-${i}`}
                    role="option"
                    aria-selected={i === active}
                    onMouseMove={() => onHover(i)}
                    onMouseDown={(e) => e.preventDefault()}
                    onClick={() => onPick(it)}
                    className={`flex cursor-pointer gap-2.5 rounded-[3px] px-2 text-[14px] ${long ? "items-start py-1.5" : "h-9 items-center"} ${i === active ? "bg-surface-muted" : ""}`}
                  >
                    <Icon className={`size-3.5 shrink-0 text-text-tertiary ${long ? "mt-[3px]" : ""}`} aria-hidden="true" />
                    {long ? (
                      <span className="min-w-0 flex-1">
                        <span className="flex items-baseline gap-2">
                          <span className="font-medium">{it.label}</span>
                          {it.badge ? <span className="ui-badge">{it.badge}</span> : null}
                        </span>
                        {it.detail ? (
                          <span className="mt-0.5 line-clamp-2 t-label text-text-secondary">
                            <Marked text={it.detail} marks={it.marks} />
                          </span>
                        ) : null}
                      </span>
                    ) : (
                      <>
                        <span className={`shrink-0 ${g === "all" || g === "recent" ? "" : "font-medium"} ${g === "findings" ? "truncate" : ""}`}>{it.label}</span>
                        {it.detail ? <span className={`truncate ${g === "all" ? "font-mono text-[12px] tabular text-text-tertiary" : "text-text-secondary"}`}>{it.detail}</span> : null}
                        {it.badge ? <span className="ui-badge ml-auto shrink-0">{it.badge}</span> : null}
                        {i === active ? <CornerDownLeft className={`size-3.5 shrink-0 text-text-tertiary ${it.badge ? "" : "ml-auto"}`} aria-hidden="true" /> : null}
                      </>
                    )}
                  </li>
                );
              })}
            </ul>
          </li>
        );
      })}
    </>
  );
}

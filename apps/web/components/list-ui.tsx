// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { ArrowDown, ArrowUp, ArrowUpDown, X } from "lucide-react";
import { getTranslations } from "next-intl/server";
import type { ReactNode } from "react";
import { Link } from "@/i18n/navigation";
import type { Paged } from "@/lib/list-query";
import { MultiSelect, type MultiOption } from "./multi-select";

/**
 * The parts every list page shares (docs/DESIGN.md „List page“): a one-line title with the count,
 * a bar of filters (multi-selects, a text field, a year range), the chips of what is chosen with the
 * result count, pagination, sortable column headers and the empty state. Server components; the
 * client parts are FilterForm and MultiSelect.
 */

/** The one-line title, with the count of what is listed beside it in mono. */
export function ListTitle({ id, children, count, after }: { id?: string; children: ReactNode; count?: ReactNode; after?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
      <h1 id={id} className="t-title">{children}</h1>
      {count !== undefined ? <span className="font-mono text-[13px] tabular text-text-tertiary">{count}</span> : null}
      {after ? <span className="ml-auto t-label">{after}</span> : null}
    </div>
  );
}

/** A multi-select with the site's labels. */
export async function FilterMulti({ name, label, options, selected }: { name: string; label: string; options: MultiOption[]; selected: readonly string[] }) {
  const tl = await getTranslations("list");
  return <MultiSelect name={name} label={label} options={options} selected={selected} labels={{ only: tl("only"), clear: tl("clearOne"), filter: tl("filterOptions") }} />;
}

/** A native select with its name as a quiet inline label (single choices: sort, view, years). */
export function FilterSelect({
  name,
  label,
  value,
  all,
  options,
}: {
  name: string;
  label: string;
  value: string | number | undefined;
  all: string;
  options: { value: string | number; label: string }[];
}) {
  return (
    <label className="ui-btn relative gap-2 pr-1 font-normal focus-within:border-text-secondary">
      <span className="text-text-secondary">{label}</span>
      <select
        name={name}
        defaultValue={value === undefined ? "" : String(value)}
        className="h-full max-w-[14rem] cursor-pointer bg-transparent pr-1 text-[13px] font-medium text-text-primary focus:outline-none"
      >
        <option value="">{all}</option>
        {options.map((o) => (
          <option key={o.value} value={String(o.value)}>{o.label}</option>
        ))}
      </select>
    </label>
  );
}

/** Two selects, „от“ and „до“, for a year range. */
export async function FilterYears({ label, years, ot, to }: { label: string; years: number[]; ot?: number; to?: number }) {
  const tl = await getTranslations("list");
  const opts = years.map((y) => ({ value: y, label: String(y) }));
  return (
    <span role="group" aria-label={label} className="inline-flex items-center">
      <span className="sr-only">{label}</span>
      <FilterSelect name="ot" label={`${label} ${tl("from")}`} value={ot} all="…" options={[...opts].reverse()} />
      <span className="px-1 text-text-tertiary" aria-hidden="true">–</span>
      <FilterSelect name="do" label={tl("to")} value={to} all="…" options={opts} />
    </span>
  );
}

export function FilterText({ name, label, value, placeholder }: { name: string; label: string; value: string; placeholder: string }) {
  return (
    <label className="flex min-w-0 flex-1 sm:flex-none">
      <span className="sr-only">{label}</span>
      <input type="search" name={name} defaultValue={value} placeholder={placeholder} maxLength={200} className="ui-input w-full sm:w-56" />
    </label>
  );
}

export interface Chip {
  key: string;
  /** The filter's name, shown quieter before the value. */
  facet: string;
  label: string;
  /** The same page without this value. */
  href: string;
}

/**
 * What is chosen, one removable chip per value, „Изчистете всички“, and the result count
 * (announced politely). Nothing but the count when nothing is chosen.
 */
export async function FilterChips({ chips, clearHref, count }: { chips: Chip[]; clearHref: string; count: string }) {
  const tl = await getTranslations("list");
  return (
    <div className="mt-3 flex flex-wrap items-center gap-1.5">
      {chips.map((c) => (
        <span key={c.key} className="ui-chip">
          <span>{c.facet}:</span>
          <span className="max-w-[16rem] truncate">{c.label}</span>
          <Link href={c.href} scroll={false} aria-label={tl("remove", { what: `${c.facet}: ${c.label}` })}>
            <X className="size-3" aria-hidden="true" />
          </Link>
        </span>
      ))}
      {chips.length > 1 ? (
        <Link href={clearHref} scroll={false} className="ml-1 t-meta text-text-secondary underline-offset-4 hover:text-text-primary hover:underline">
          {tl("clearAll")}
        </Link>
      ) : null}
      <span className="ml-auto font-mono text-[12px] tabular text-text-tertiary" aria-live="polite">{count}</span>
    </div>
  );
}

/** Nothing matches: one line and one way out. */
export async function EmptyState({ clearHref, colSpan }: { clearHref?: string; colSpan?: number }) {
  const tl = await getTranslations("list");
  const body = (
    <div className="py-12 text-center">
      <p className="t-body text-text-secondary">{tl("empty")}</p>
      {clearHref ? (
        <Link href={clearHref} className="ui-btn mt-3">{tl("clearFilters")}</Link>
      ) : null}
    </div>
  );
  return colSpan ? (
    <tr className="hover:!bg-transparent">
      <td colSpan={colSpan}>{body}</td>
    </tr>
  ) : (
    body
  );
}

export function Pagination<T>({ paged, href, labels }: { paged: Paged<T>; href: (page: number) => string; labels: { nav: string; prev: string; next: string; page: string; range: string } }) {
  return (
    <div className="mt-3 flex flex-wrap items-center justify-between gap-3 t-label">
      <p className="font-mono text-[12px] tabular text-text-tertiary">{labels.range}</p>
      {paged.pages > 1 ? (
        <nav aria-label={labels.nav} className="flex items-center gap-1">
          {paged.page > 1 ? (
            <Link href={href(paged.page - 1)} rel="prev" className="ui-btn ui-btn--ghost">‹ {labels.prev}</Link>
          ) : (
            <span className="ui-btn ui-btn--ghost" aria-disabled="true">‹ {labels.prev}</span>
          )}
          <span className="px-2 font-mono text-[12px] tabular text-text-secondary">{labels.page}</span>
          {paged.page < paged.pages ? (
            <Link href={href(paged.page + 1)} rel="next" className="ui-btn ui-btn--ghost">{labels.next} ›</Link>
          ) : (
            <span className="ui-btn ui-btn--ghost" aria-disabled="true">{labels.next} ›</span>
          )}
        </nav>
      ) : null}
    </div>
  );
}

/** A column header that sorts by link: the sort is in the URL like every other filter. */
export function SortHeader({ label, active, dir, href, numeric, title }: { label: string; active: boolean; dir: 1 | -1; href: string; numeric?: boolean; title: string }) {
  const Icon = active ? (dir === 1 ? ArrowUp : ArrowDown) : ArrowUpDown;
  return (
    <Link
      href={href}
      title={title}
      scroll={false}
      className={`inline-flex items-center gap-1 hover:text-text-primary ${numeric ? "flex-row-reverse" : ""} ${active ? "text-text-primary" : ""}`}
    >
      <span>{label}</span>
      <Icon className={`size-3 shrink-0 ${active ? "" : "opacity-40"}`} aria-hidden="true" />
    </Link>
  );
}

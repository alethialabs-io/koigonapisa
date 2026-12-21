// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { ArrowDown, ArrowUp, ArrowUpDown } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "@/i18n/navigation";
import type { Paged } from "@/lib/list-query";

/**
 * The parts every list page shares (docs/DESIGN.md „Page anatomy“): section tabs, a compact title
 * with the count, a row of filters, pagination and sortable column headers. Server components; the
 * only client part is FilterForm (components/filter-form.tsx).
 */

const SECTIONS = [
  ["/aktove", "acts"],
  ["/komisii", "committees"],
  ["/pokritie", "coverage"],
] as const;

export function SectionTabs({ current, label, names }: { current: (typeof SECTIONS)[number][0]; label: string; names: Record<(typeof SECTIONS)[number][1], string> }) {
  return (
    <nav aria-label={label} className="flex flex-wrap gap-x-5 gap-y-1 border-b border-border text-[13px]">
      {SECTIONS.map(([href, key]) => (
        <Link
          key={href}
          href={href}
          aria-current={href === current ? "page" : undefined}
          className={`-mb-px border-b pb-2 transition-colors ${href === current ? "border-text-primary text-text-primary" : "border-transparent text-text-secondary hover:text-text-primary"}`}
        >
          {names[key]}
        </Link>
      ))}
    </nav>
  );
}

/** h1 at 22 px with the count beside it; no lede. */
export function ListTitle({ id, children, count, after }: { id?: string; children: ReactNode; count?: ReactNode; after?: ReactNode }) {
  return (
    <div className="mt-6 flex flex-wrap items-baseline gap-x-3 gap-y-1">
      <h1 id={id} className="text-[22px] font-medium tracking-[-0.01em]">{children}</h1>
      {count !== undefined ? <span className="font-mono text-[13px] tabular text-text-tertiary">{count}</span> : null}
      {after ? <span className="ml-auto text-[13px]">{after}</span> : null}
    </div>
  );
}

/** A native select with its name as a quiet inline label. */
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
    <label className="inline-flex h-9 items-center gap-2 rounded-md border border-border bg-surface pl-3 text-[13px] text-text-secondary focus-within:border-text-secondary">
      <span>{label}</span>
      <select
        name={name}
        defaultValue={value === undefined ? "" : String(value)}
        className="h-full max-w-[16rem] cursor-pointer appearance-auto rounded-r-md bg-transparent pr-2 text-[13.5px] text-text-primary focus:outline-none"
      >
        <option value="">{all}</option>
        {options.map((o) => (
          <option key={o.value} value={String(o.value)}>{o.label}</option>
        ))}
      </select>
    </label>
  );
}

export function FilterText({ name, label, value, placeholder }: { name: string; label: string; value: string; placeholder: string }) {
  return (
    <label className="inline-flex">
      <span className="sr-only">{label}</span>
      <input
        type="search"
        name={name}
        defaultValue={value}
        placeholder={placeholder}
        maxLength={200}
        className="h-9 w-60 rounded-md border border-border bg-surface px-3 text-[14px] text-text-primary placeholder:text-text-tertiary focus:border-text-secondary focus:outline-none"
      />
    </label>
  );
}

export function Pagination<T>({ paged, href, labels }: { paged: Paged<T>; href: (page: number) => string; labels: { nav: string; prev: string; next: string; page: string; range: string } }) {
  return (
    <div className="mt-4 flex flex-wrap items-center justify-between gap-3 text-[13px]">
      <p className="font-mono text-[12px] tabular text-text-tertiary" aria-live="polite">{labels.range}</p>
      {paged.pages > 1 ? (
        <nav aria-label={labels.nav} className="flex items-center gap-4">
          {paged.page > 1 ? (
            <Link href={href(paged.page - 1)} rel="prev" className="mc-link">‹ {labels.prev}</Link>
          ) : (
            <span className="text-text-tertiary" aria-hidden="true">‹ {labels.prev}</span>
          )}
          <span className="font-mono text-[12px] tabular text-text-secondary">{labels.page}</span>
          {paged.page < paged.pages ? (
            <Link href={href(paged.page + 1)} rel="next" className="mc-link">{labels.next} ›</Link>
          ) : (
            <span className="text-text-tertiary" aria-hidden="true">{labels.next} ›</span>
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
      className={`vx-eyebrow inline-flex items-center gap-1.5 hover:text-text-primary ${numeric ? "flex-row-reverse" : ""} ${active ? "!text-text-primary" : ""}`}
    >
      <span>{label}</span>
      <Icon className={`size-3 shrink-0 ${active ? "" : "opacity-40"}`} aria-hidden="true" />
    </Link>
  );
}

// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { Search } from "lucide-react";
import { useCallback, useEffect, useRef } from "react";
import { fold } from "@/lib/search-text";
import { OptionList, type SearchOption } from "./search/search-options";
import { useSearchBox } from "./search/use-search-box";

export interface PaletteLabels {
  open: string;
  placeholder: string;
  acts: string;
  pages: string;
  /** „Всички резултати за „{q}““; `{q}` is replaced. */
  text: string;
  /** „Отворете проблем {id}“; `{id}` is replaced. */
  finding: string;
  empty: string;
  loading: string;
  hint: string;
  close: string;
}

export interface PaletteProps {
  places: { href: string; label: string }[];
  labels: PaletteLabels;
  onClose: () => void;
}

/**
 * The command palette (docs/DESIGN.md „Navigation“, Geist's Command Menu): the site's search
 * engine as you type (lib/search-engine.ts: the provision a citation names, acts, problems, text
 * hits), the places of the site, a problem by its id, and the recent searches. A modal <dialog>:
 * focus stays inside, Esc closes, focus returns to the button.
 */
export function CommandPalette({ places, labels, onClose }: PaletteProps) {
  const dialog = useRef<HTMLDialogElement>(null);
  const extra = useCallback(
    (q: string): SearchOption[] => {
      const out: SearchOption[] = [];
      if (/^[a-z0-9-]+--[a-z0-9-]+$/i.test(q)) out.push({ id: "finding", group: "pages", label: labels.finding.replace("{id}", q), href: `/nahodka/${q}` });
      const n = fold(q);
      for (const p of places) if (!q || fold(p.label).includes(n)) out.push({ id: `p:${p.href}`, group: "pages", label: p.label, href: p.href });
      return out;
    },
    [places, labels.finding],
  );
  const box = useSearchBox({ extra, eager: true, onGo: () => dialog.current?.close() });
  const { t } = box;
  const typed = box.q.trim();

  useEffect(() => {
    dialog.current?.showModal();
  }, []);

  useEffect(() => {
    document.getElementById(`cp-${box.active}`)?.scrollIntoView({ block: "nearest" });
  }, [box.active]);

  const nothing = typed && box.result && !box.loading && !box.items.some((i) => i.group !== "all");

  return (
    <dialog
      ref={dialog}
      aria-label={labels.open}
      onClose={onClose}
      onClick={(e) => {
        if (e.target === dialog.current) dialog.current?.close();
      }}
      className="ui-pop mx-auto mt-[12vh] w-[min(42rem,calc(100vw-1.5rem))] overflow-hidden rounded-xl p-0 text-text-primary backdrop:bg-[var(--scrim,oklch(0.09_0_0/0.4))]"
    >
      <div className="flex items-center gap-2 border-b border-border px-3">
        <Search className="size-4 shrink-0 text-text-tertiary" aria-hidden="true" />
        <input
          autoFocus
          role="combobox"
          aria-expanded="true"
          aria-controls="cp"
          aria-activedescendant={box.active >= 0 && box.items.length ? `cp-${box.active}` : undefined}
          aria-autocomplete="list"
          autoComplete="off"
          spellCheck={false}
          value={box.q}
          onChange={(e) => box.setQ(e.target.value)}
          onKeyDown={box.onKeyDown}
          placeholder={labels.placeholder}
          className="h-12 flex-1 bg-transparent text-[15px] placeholder:text-text-tertiary focus:outline-none"
        />
        {box.loading ? <span className="t-meta text-text-tertiary" aria-hidden="true">…</span> : null}
        <button type="button" onClick={() => dialog.current?.close()} className="ui-kbd cursor-pointer" aria-label={labels.close}>
          Esc
        </button>
      </div>
      {typed && box.result?.understood ? <p className="border-b border-border-faint px-3 py-1.5 t-meta text-text-tertiary">{t("understood", { q: box.result.understood })}</p> : null}
      <ul id="cp" role="listbox" aria-label={labels.open} className="max-h-[min(60vh,30rem)] overflow-y-auto p-1">
        <OptionList
          id="cp"
          items={box.items}
          active={box.active}
          onPick={box.pick}
          onHover={box.setActive}
          heading={(g) => (g === "all" ? "" : g === "pages" ? labels.pages : g === "acts" ? labels.acts : t(g))}
          action={(g) =>
            g === "recent" ? (
              <button type="button" onClick={box.clearRecent} className="t-meta text-text-tertiary hover:text-text-primary">
                {t("clearRecent")}
              </button>
            ) : null
          }
        />
      </ul>
      {nothing ? (
        <p className="border-t border-border-faint px-3 py-3 t-label text-text-secondary">
          {t("empty", { q: typed })}{" "}
          {box.result?.suggestion ? (
            <button type="button" onClick={() => box.setQ(box.result!.suggestion!)} className="mc-link">
              {t("didYouMean", { q: box.result.suggestion })}
            </button>
          ) : (
            <span className="text-text-tertiary">{t("examples")}</span>
          )}
        </p>
      ) : box.result?.suggestion && typed ? (
        <p className="border-t border-border-faint px-3 py-2 t-label">
          <button type="button" onClick={() => box.setQ(box.result!.suggestion!)} className="mc-link">
            {t("didYouMean", { q: box.result.suggestion })}
          </button>
        </p>
      ) : null}
      <p className="border-t border-border px-3 py-2 t-meta text-text-tertiary">{labels.hint}</p>
    </dialog>
  );
}

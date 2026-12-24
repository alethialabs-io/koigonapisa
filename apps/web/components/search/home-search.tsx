// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { Search } from "lucide-react";
import { useId, useRef, useState } from "react";
import { OptionList } from "./search-options";
import { useSearchBox } from "./use-search-box";

/**
 * The home page's search (docs/SEARCH.md): a plain GET form to /tarsene that works without
 * JavaScript and, with it, shows results as you type under the field (Geist's combobox): the
 * provision a citation names, acts, problems and the best text hits. ↑/↓ move, Enter opens the
 * active option (or the results page), Esc closes.
 */
export function HomeSearch({ label, placeholder, submit }: { label: string; placeholder: string; submit: string }) {
  const box = useSearchBox({});
  const [open, setOpen] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const id = useId();
  const listId = `${id}-list`;
  const { t } = box;
  const typed = box.q.trim();
  const showing = open && (typed ? box.items.length > 0 : box.items.some((i) => i.group === "recent"));
  const empty = typed && box.result && !box.loading && !box.result.total && !box.result.acts.length && !box.result.jump && !box.result.findings.length;

  return (
    <form
      action="/tarsene"
      method="get"
      role="search"
      className="relative mt-4 flex max-w-3xl gap-2"
      onSubmit={(e) => {
        e.preventDefault();
        if (box.active >= 0 && box.items[box.active]) box.pick(box.items[box.active]);
        else box.submit();
      }}
    >
      <label className="relative flex-1">
        <span className="sr-only">{label}</span>
        <Search className="pointer-events-none absolute left-3.5 top-1/2 size-4 -translate-y-1/2 text-text-tertiary" aria-hidden="true" />
        <input
          ref={input}
          type="search"
          name="q"
          maxLength={200}
          autoComplete="off"
          spellCheck={false}
          placeholder={placeholder}
          value={box.q}
          role="combobox"
          aria-expanded={showing}
          aria-controls={listId}
          aria-autocomplete="list"
          aria-activedescendant={showing && box.active >= 0 ? `${listId}-${box.active}` : undefined}
          onChange={(e) => {
            box.setQ(e.target.value);
            setOpen(true);
          }}
          onFocus={() => setOpen(true)}
          onBlur={() => setOpen(false)}
          onKeyDown={(e) => {
            if (e.key === "Escape") {
              e.preventDefault();
              if (showing) setOpen(false);
              else box.setQ("");
              return;
            }
            if (!showing && (e.key === "ArrowDown" || e.key === "ArrowUp")) setOpen(true);
            if (e.key === "Enter") return; // the form's submit handler opens the active option
            box.onKeyDown(e);
          }}
          className="ui-input ui-input--lg w-full pl-10 [&::-webkit-search-cancel-button]:appearance-none"
        />
      </label>
      <button type="submit" className="ui-btn ui-btn--primary ui-btn--lg">{submit}</button>
      {showing ? (
        <div className="ui-pop absolute inset-x-0 top-[calc(100%+6px)] z-20 overflow-hidden rounded-lg">
          {typed && box.result?.understood ? <p className="border-b border-border-faint px-3 py-1.5 t-meta text-text-tertiary">{t("understood", { q: box.result.understood })}</p> : null}
          <ul id={listId} role="listbox" aria-label={label} className="max-h-[min(60vh,28rem)] overflow-y-auto p-1">
            <OptionList
              id={listId}
              items={box.items}
              active={box.active}
              onPick={box.pick}
              onHover={box.setActive}
              heading={(g) => (g === "all" ? "" : t(g === "texts" ? "texts" : g))}
              action={(g) =>
                g === "recent" ? (
                  <button type="button" onMouseDown={(e) => e.preventDefault()} onClick={box.clearRecent} className="t-meta text-text-tertiary hover:text-text-primary">
                    {t("clearRecent")}
                  </button>
                ) : null
              }
            />
          </ul>
          {empty ? (
            <p className="border-t border-border-faint px-3 py-2 t-label text-text-secondary">
              {t("empty", { q: typed })}{" "}
              {box.result?.suggestion ? (
                <button type="button" onMouseDown={(e) => e.preventDefault()} onClick={() => box.setQ(box.result!.suggestion!)} className="mc-link">
                  {t("didYouMean", { q: box.result.suggestion })}
                </button>
              ) : (
                <span className="text-text-tertiary">{t("examples")}</span>
              )}
            </p>
          ) : box.result?.suggestion ? (
            <p className="border-t border-border-faint px-3 py-2 t-label">
              <button type="button" onMouseDown={(e) => e.preventDefault()} onClick={() => box.setQ(box.result!.suggestion!)} className="mc-link">
                {t("didYouMean", { q: box.result.suggestion })}
              </button>
            </p>
          ) : null}
          <p className="border-t border-border px-3 py-1.5 t-meta text-text-tertiary">{t("hint")}</p>
        </div>
      ) : null}
      <p className="sr-only" aria-live="polite">
        {typed && box.result && !box.loading ? t("text", { q: typed }) + (box.result.total ? ` · ${box.result.total}` : "") : ""}
      </p>
    </form>
  );
}

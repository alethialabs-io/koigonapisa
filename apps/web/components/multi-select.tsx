// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { Check, ChevronDown } from "lucide-react";
import { useEffect, useRef, useState, type KeyboardEvent } from "react";

export interface MultiOption {
  value: string;
  label: string;
  /** How many items this value would list, given the other filters. */
  count?: number;
}

/**
 * Geist's Multi Select on a native <details> (docs/DESIGN.md „Multi-select“): checkboxes named
 * `name`, so the enclosing GET form sends them without JavaScript. With it, the choice applies when
 * the panel closes (one navigation per choice, not per tick); Esc and a click outside close it;
 * ↑/↓ move between rows; „само това“ keeps one value.
 */
export function MultiSelect({
  name,
  label,
  options,
  selected,
  labels,
}: {
  name: string;
  label: string;
  options: MultiOption[];
  selected: readonly string[];
  labels: { only: string; clear: string; filter: string };
}) {
  const ref = useRef<HTMLDetailsElement>(null);
  const [chosen, setChosen] = useState<string[]>(() => options.filter((o) => selected.includes(o.value)).map((o) => o.value));
  const [needle, setNeedle] = useState("");
  const dirty = useRef(false);

  const close = (focus = true) => {
    const d = ref.current;
    if (!d?.open) return;
    d.open = false;
    if (focus) d.querySelector("summary")?.focus();
  };

  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    const onDoc = (e: PointerEvent) => {
      if (d.open && !d.contains(e.target as Node)) close(false);
    };
    document.addEventListener("pointerdown", onDoc);
    return () => document.removeEventListener("pointerdown", onDoc);
  }, []);

  const onToggle = () => {
    const d = ref.current;
    if (!d) return;
    if (d.open) {
      // Keep the panel on the screen: a trigger near the right edge opens it leftwards.
      const panel = d.querySelector<HTMLElement>("[role=group]");
      if (panel) {
        panel.style.left = "0px";
        const over = panel.getBoundingClientRect().right - (window.innerWidth - 8);
        if (over > 0) panel.style.left = `${-over}px`;
      }
      requestAnimationFrame(() => d.querySelector<HTMLInputElement>("input[type=search], input[type=checkbox]")?.focus());
    } else if (dirty.current) {
      dirty.current = false;
      d.closest("form")?.requestSubmit();
    }
  };

  const set = (next: string[]) => {
    dirty.current = true;
    setChosen(next);
  };

  const onKey = (e: KeyboardEvent<HTMLDivElement>) => {
    if (e.key === "Escape") {
      e.preventDefault();
      close();
      return;
    }
    if (e.key === "Enter" && e.target instanceof HTMLInputElement && e.target.type === "checkbox") {
      e.preventDefault();
      close();
      return;
    }
    if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return;
    const boxes = [...(ref.current?.querySelectorAll<HTMLInputElement>("input[type=checkbox]") ?? [])].filter((b) => b.offsetParent !== null);
    const i = boxes.indexOf(document.activeElement as HTMLInputElement);
    const next = e.key === "ArrowDown" ? boxes[Math.min(boxes.length - 1, i + 1)] : boxes[Math.max(0, i - 1)];
    next?.focus();
    e.preventDefault();
  };

  const shown = needle ? options.filter((o) => o.label.toLocaleLowerCase("bg").includes(needle.toLocaleLowerCase("bg"))) : options;
  const summary = chosen.length === 0 ? null : chosen.length === 1 ? options.find((o) => o.value === chosen[0])?.label : String(chosen.length);

  return (
    <details ref={ref} className="ui-ms relative" onToggle={onToggle}>
      <summary className="ui-btn max-w-[18rem] font-normal" aria-label={summary ? `${label}: ${summary}` : label}>
        <span className="text-text-secondary">{label}</span>
        {summary ? <span className="truncate font-medium text-text-primary">{summary}</span> : null}
        <ChevronDown className="size-3.5 shrink-0 text-text-tertiary" aria-hidden="true" />
      </summary>
      <div role="group" aria-label={label} onKeyDown={onKey} className="ui-pop absolute left-0 top-[calc(100%+4px)] w-[min(20rem,calc(100vw-2rem))] p-1">
        {options.length > 8 ? (
          <input
            type="search"
            value={needle}
            onChange={(e) => setNeedle(e.target.value)}
            placeholder={labels.filter}
            aria-label={labels.filter}
            form="__none"
            className="ui-input mb-1 w-full"
          />
        ) : null}
        <ul className="max-h-72 overflow-y-auto">
          {shown.map((o) => {
            const on = chosen.includes(o.value);
            return (
              <li key={o.value} className="group relative flex items-center rounded-[2px] hover:bg-surface-muted focus-within:bg-surface-muted">
                <label className="flex min-h-8 flex-1 cursor-pointer items-center gap-2 py-1.5 pl-2 pr-16 text-[13px]">
                  <input
                    type="checkbox"
                    name={name}
                    value={o.value}
                    checked={on}
                    onChange={(e) => set(e.target.checked ? [...chosen, o.value] : chosen.filter((v) => v !== o.value))}
                    className="peer sr-only"
                  />
                  <span
                    aria-hidden="true"
                    className={`grid size-4 shrink-0 place-items-center rounded-[2px] border peer-focus-visible:outline peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 ${on ? "border-ink bg-ink text-ink-foreground" : "border-border-strong bg-surface"}`}
                  >
                    {on ? <Check className="size-3" strokeWidth={2.5} /> : null}
                  </span>
                  <span className={`flex-1 ${o.count === 0 && !on ? "text-text-tertiary" : ""}`}>{o.label}</span>
                </label>
                {o.count !== undefined ? (
                  <span className="pointer-events-none absolute right-2 font-mono text-[11.5px] tabular text-text-tertiary group-hover:opacity-0 group-focus-within:opacity-0">{o.count}</span>
                ) : null}
                <button
                  type="button"
                  onClick={() => set([o.value])}
                  className="absolute right-1 hidden h-6 rounded-[2px] px-1.5 text-[11.5px] text-text-secondary hover:bg-surface hover:text-text-primary group-hover:block group-focus-within:block"
                >
                  {labels.only}
                </button>
              </li>
            );
          })}
        </ul>
        {chosen.length ? (
          <div className="mt-1 border-t border-border-faint px-2 pt-1.5 pb-1">
            <button type="button" onClick={() => set([])} className="text-[12px] text-text-secondary hover:text-text-primary">
              {labels.clear}
            </button>
          </div>
        ) : null}
      </div>
    </details>
  );
}

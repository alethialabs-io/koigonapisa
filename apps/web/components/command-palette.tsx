// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { FileText, Search, SquareArrowOutUpRight } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";

export interface PaletteLabels {
  open: string;
  placeholder: string;
  acts: string;
  pages: string;
  /** „Търсене в текстовете: „{q}““; `{q}` is replaced. */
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

/** One act as /api/palette sends it: slug, abbreviation, title, automatic. */
type PaletteAct = [string, string, string, 0 | 1];

let acts: Promise<PaletteAct[]> | undefined;
function loadActs(): Promise<PaletteAct[]> {
  acts ??= fetch("/api/palette")
    .then((r) => (r.ok ? (r.json() as Promise<PaletteAct[]>) : []))
    .catch(() => {
      acts = undefined;
      return [];
    });
  return acts;
}

interface Item {
  id: string;
  group: "acts" | "pages" | "text";
  label: string;
  detail?: string;
  href: string;
}

const norm = (s: string) => s.toLocaleLowerCase("bg").normalize("NFC");

/** Abbreviation first, then the title's start, then anywhere in the title. */
function rankActs(list: PaletteAct[], q: string): PaletteAct[] {
  const n = norm(q);
  const score = ([slug, short, title]: PaletteAct) => {
    const s = norm(short);
    const t = norm(title);
    if (s === n || slug === n) return 0;
    if (s.startsWith(n)) return 1;
    if (t.startsWith(n)) return 2;
    if (t.includes(` ${n}`)) return 3;
    if (t.includes(n) || s.includes(n)) return 4;
    return 9;
  };
  return list
    .map((a) => [a, score(a)] as const)
    .filter(([, s]) => s < 9)
    .sort((x, y) => x[1] - y[1] || x[0][1].length - y[0][1].length)
    .map(([a]) => a);
}

/**
 * The command palette (docs/DESIGN.md „Navigation“, Geist's Command Menu): find an act by its
 * abbreviation or name, go to a place, open a problem by its id, or search the texts of the laws.
 * A modal <dialog>: focus stays inside, Esc closes, focus returns to the button.
 */
export function CommandPalette({ places, labels, onClose }: PaletteProps) {
  const router = useRouter();
  const dialog = useRef<HTMLDialogElement>(null);
  const [q, setQ] = useState("");
  const [list, setList] = useState<PaletteAct[] | null>(null);
  const [active, setActive] = useState(0);

  useEffect(() => {
    dialog.current?.showModal();
    void loadActs().then(setList);
  }, []);

  const items = useMemo<Item[]>(() => {
    const t = q.trim();
    const out: Item[] = [];
    if (/^[a-z0-9-]+--[a-z0-9-]+$/i.test(t)) out.push({ id: "finding", group: "pages", label: labels.finding.replace("{id}", t), href: `/nahodka/${t}` });
    const actsShown = t ? rankActs(list ?? [], t).slice(0, 8) : (list ?? []).filter(([, , , auto]) => !auto).slice(0, 6);
    for (const [slug, short, title] of actsShown) out.push({ id: `a:${slug}`, group: "acts", label: short, detail: title, href: `/akt/${slug}` });
    const n = norm(t);
    for (const p of places) if (!t || norm(p.label).includes(n)) out.push({ id: `p:${p.href}`, group: "pages", label: p.label, href: p.href });
    if (t) out.push({ id: "text", group: "text", label: labels.text.replace("{q}", t), href: `/tarsene?${new URLSearchParams({ q: t })}` });
    return out;
  }, [q, list, places, labels]);

  useEffect(() => {
    document.getElementById(`cp-${active}`)?.scrollIntoView({ block: "nearest" });
  }, [active]);

  const go = (item: Item | undefined) => {
    if (!item) return;
    dialog.current?.close();
    router.push(item.href);
  };

  const onKey = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActive((i) => Math.min(items.length - 1, i + 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActive((i) => Math.max(0, i - 1));
    } else if (e.key === "Enter") {
      e.preventDefault();
      go(items[active]);
    }
  };

  const groups: [Item["group"], string][] = [
    ["acts", labels.acts],
    ["pages", labels.pages],
    ["text", ""],
  ];

  return (
    <dialog
      ref={dialog}
      aria-label={labels.open}
      onClose={onClose}
      onClick={(e) => {
        if (e.target === dialog.current) dialog.current?.close();
      }}
      className="ui-pop mx-auto mt-[12vh] w-[min(40rem,calc(100vw-1.5rem))] overflow-hidden rounded-xl p-0 text-text-primary backdrop:bg-[var(--scrim,oklch(0.09_0_0/0.4))]"
    >
      <div className="flex items-center gap-2 border-b border-border px-3">
        <Search className="size-4 shrink-0 text-text-tertiary" aria-hidden="true" />
        <input
          autoFocus
          role="combobox"
          aria-expanded="true"
          aria-controls="cp-list"
          aria-activedescendant={items.length ? `cp-${active}` : undefined}
          aria-autocomplete="list"
          value={q}
          onChange={(e) => {
            setQ(e.target.value);
            setActive(0);
          }}
          onKeyDown={onKey}
          placeholder={labels.placeholder}
          className="h-12 flex-1 bg-transparent text-[15px] placeholder:text-text-tertiary focus:outline-none"
        />
        <button type="button" onClick={() => dialog.current?.close()} className="ui-kbd cursor-pointer" aria-label={labels.close}>
          Esc
        </button>
      </div>
      <ul id="cp-list" role="listbox" aria-label={labels.open} className="max-h-[min(60vh,26rem)] overflow-y-auto p-1">
        {list === null && !q ? <li className="px-3 py-6 text-center t-label text-text-tertiary">{labels.loading}</li> : null}
        {groups.map(([g, heading]) => {
          const mine = items.map((it, i) => [it, i] as const).filter(([it]) => it.group === g);
          if (!mine.length) return null;
          return (
            <li key={g} role="presentation">
              {heading ? <p className="px-2 pt-2 pb-1 t-meta text-text-tertiary">{heading}</p> : <div className="my-1 border-t border-border-faint" />}
              <ul role="presentation">
                {mine.map(([it, i]) => (
                  <li
                    key={it.id}
                    id={`cp-${i}`}
                    role="option"
                    aria-selected={i === active}
                    onMouseMove={() => setActive(i)}
                    onClick={() => go(it)}
                    className={`flex h-9 cursor-pointer items-center gap-2.5 rounded-[3px] px-2 text-[14px] ${i === active ? "bg-surface-muted" : ""}`}
                  >
                    {g === "acts" ? (
                      <FileText className="size-3.5 shrink-0 text-text-tertiary" aria-hidden="true" />
                    ) : g === "text" ? (
                      <Search className="size-3.5 shrink-0 text-text-tertiary" aria-hidden="true" />
                    ) : (
                      <SquareArrowOutUpRight className="size-3.5 shrink-0 text-text-tertiary" aria-hidden="true" />
                    )}
                    <span className="shrink-0 font-medium">{it.label}</span>
                    {it.detail ? <span className="truncate text-text-secondary">{it.detail}</span> : null}
                  </li>
                ))}
              </ul>
            </li>
          );
        })}
        {q && list !== null && !items.some((i) => i.group !== "text") ? <li className="px-3 py-3 t-label text-text-tertiary">{labels.empty}</li> : null}
      </ul>
      <p className="border-t border-border px-3 py-2 t-meta text-text-tertiary">{labels.hint}</p>
    </dialog>
  );
}

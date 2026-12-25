// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { Search } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState, type ComponentType } from "react";
import type { PaletteLabels, PaletteProps } from "./command-palette";

/**
 * The search button in the top bar and the ⌘K / Ctrl+K / „/“ shortcut (docs/DESIGN.md
 * „Navigation“). Without JavaScript it is a link to /tarsene. The palette's code loads on the first
 * open, so no page pays for it up front (the blocking-time budget).
 */
export function PaletteButton({ places, labels }: { places: { href: string; label: string }[]; labels: PaletteLabels }) {
  const [Palette, setPalette] = useState<ComponentType<PaletteProps> | null>(null);
  const [open, setOpen] = useState(false);
  const button = useRef<HTMLAnchorElement>(null);

  const show = () => {
    setOpen(true);
    if (!Palette) void import("./command-palette").then((m) => setPalette(() => m.CommandPalette));
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const typing = e.target instanceof HTMLElement && (e.target.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName));
      if ((e.key === "k" || e.key === "K") && (e.metaKey || e.ctrlKey)) {
        e.preventDefault();
        show();
      } else if (e.key === "/" && !typing && !e.metaKey && !e.ctrlKey && !e.altKey) {
        e.preventDefault();
        show();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  });

  return (
    <>
      <Link
        ref={button}
        prefetch={false}
        href="/tarsene"
        onClick={(e) => {
          e.preventDefault();
          show();
        }}
        aria-haspopup="dialog"
        aria-keyshortcuts="Meta+K Control+K /"
        className="ui-btn w-9 px-0 font-normal text-text-secondary sm:w-56 sm:justify-start sm:px-2.5 lg:w-48 xl:w-60"
      >
        <Search className="size-3.5 shrink-0" aria-hidden="true" />
        <span className="hidden flex-1 text-left sm:inline">{labels.open}</span>
        <kbd className="hidden sm:inline-flex">⌘K</kbd>
        <span className="sr-only sm:hidden">{labels.open}</span>
      </Link>
      {open && Palette ? (
        <Palette
          places={places}
          labels={labels}
          onClose={() => {
            setOpen(false);
            button.current?.focus();
          }}
        />
      ) : null}
    </>
  );
}

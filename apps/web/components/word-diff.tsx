// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { DiffRun } from "@/lib/legal/diff";

/** A word-level diff: deletions struck through, insertions underlined. */
export function WordDiff({ diff }: { diff: DiffRun[] }) {
  return (
    <p className="mc-text mt-2 whitespace-pre-wrap text-[14px] leading-relaxed">
      {diff.map((r, i) =>
        r.op === "same" ? (
          <span key={i}>{r.text}</span>
        ) : r.op === "del" ? (
          <del key={i} className="bg-surface-sunken text-text-tertiary line-through decoration-text-tertiary">{r.text}</del>
        ) : (
          <ins key={i} className="bg-surface-muted font-medium no-underline underline-offset-2 [text-decoration-line:underline]">{r.text}</ins>
        ),
      )}
    </p>
  );
}

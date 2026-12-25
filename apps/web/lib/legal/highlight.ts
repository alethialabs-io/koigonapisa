// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Split a provision's text into plain runs and reference runs, so the inspector can underline
 * each reference by status. Offsets in the data refer to the version the reference was
 * extracted from; when the displayed version differs, the quote is located again by search.
 */

export interface Span {
  start: number;
  end: number;
}

import { latinLookalikes } from "./homoglyph";

export type Run<T> = { text: string; mark?: T };

export function locate(text: string, quote: string, hint?: Span): Span | null {
  if (!quote) return null;
  if (hint && text.slice(hint.start, hint.end) === quote) return hint;
  const at = text.indexOf(quote);
  return at < 0 ? null : { start: at, end: at + quote.length };
}

/** Non-overlapping runs, first-come wins on overlap; marks keep their payload. */
export function splitRuns<T>(raw: string, marks: { quote: string; hint?: Span; mark: T }[]): Run<T>[] {
  // Shown with Latin words un-mixed (#117); one letter for one, so offsets hold.
  const text = latinLookalikes(raw);
  const spans = marks
    .map((m) => ({ span: locate(text, latinLookalikes(m.quote), m.hint), mark: m.mark }))
    .filter((x): x is { span: Span; mark: T } => x.span !== null)
    .sort((a, b) => a.span.start - b.span.start);
  const runs: Run<T>[] = [];
  let pos = 0;
  for (const { span, mark } of spans) {
    if (span.start < pos) continue;
    if (span.start > pos) runs.push({ text: text.slice(pos, span.start) });
    runs.push({ text: text.slice(span.start, span.end), mark });
    pos = span.end;
  }
  if (pos < text.length) runs.push({ text: text.slice(pos) });
  return runs;
}

// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Cyrillic look-alikes inside Latin words, for display and search only (#117). The ДВ itself
 * prints „ВUS“, „D1Е“, „ССN“, „е-Сertis“ with Cyrillic letters among Latin ones; the stored text
 * stays as the ДВ printed it, and the reader sees the Latin word. One letter for one letter, so
 * every offset into the text still holds.
 *
 * Left alone: a Roman numeral with a Cyrillic letter suffix („IIIа“, „IVб“), a Cyrillic word
 * after a hyphen („VIES-декларация“), and „Н“, which looks like H but in „VНES“ stands for I.
 */

const TO_LATIN: Record<string, string> = {
  А: "A", В: "B", С: "C", Е: "E", К: "K", М: "M", О: "O", Р: "P", Т: "T", Х: "X", У: "Y",
  а: "a", е: "e", к: "k", о: "o", р: "p", с: "c", у: "y", х: "x",
};
const LOOK = new RegExp(`[${Object.keys(TO_LATIN).join("")}]`, "g");
const CYR = /[А-Яа-яЁё]/;
const LAT = /[A-Za-z]/;
const ROMAN_SUFFIX = /^[IVXLCDM]+[а-я]$/;
const TOKEN = /[A-Za-zА-Яа-яЁё0-9]+(?:-[A-Za-zА-Яа-яЁё0-9]+)*/g;

const onlyLookalikes = (s: string) => CYR.test(s) && [...s].every((c) => !CYR.test(c) || c in TO_LATIN);
const latin = (s: string) => s.replace(LOOK, (c) => TO_LATIN[c]!);

function fixToken(tok: string): string {
  if (!LAT.test(tok) || !CYR.test(tok)) return tok;
  const parts = tok.split("-");
  const fixed = parts.map((p) => (LAT.test(p) && onlyLookalikes(p) && !ROMAN_SUFFIX.test(p) ? latin(p) : p));
  // „е-Сertis“: a lone look-alike part joins a Latin word when nothing else in it is Cyrillic.
  if (fixed.some((p, i) => p !== parts[i]) && fixed.every((p) => !CYR.test(p) || onlyLookalikes(p))) {
    return fixed.map(latin).join("-");
  }
  return fixed.join("-");
}

export function latinLookalikes(text: string): string {
  if (!LAT.test(text) || !CYR.test(text)) return text;
  return text.replace(TOKEN, fixToken);
}

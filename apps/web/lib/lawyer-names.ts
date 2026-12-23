// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Comparing a name from a qualified certificate (often in Latin) with the name a public register
 * lists (in Cyrillic). Both sides are reduced to one Latin key: Cyrillic by the official
 * streamlined system (Закон за транслитерацията, чл. 4), then the common spelling variants of
 * older passports and certificates folded together (kh/h, tz/ts, ia/ya, ju/yu, …).
 *
 * The match is strict where it matters: every word of the certificate's name must appear in the
 * register's name, in the same order, and at least two of them (a first name and a surname).
 * A register name has three words (име, презиме, фамилия); a certificate usually two or three.
 */

const CYR: Record<string, string> = {
  а: "a", б: "b", в: "v", г: "g", д: "d", е: "e", ж: "zh", з: "z", и: "i", й: "y", к: "k", л: "l",
  м: "m", н: "n", о: "o", п: "p", р: "r", с: "s", т: "t", у: "u", ф: "f", х: "h", ц: "ts", ч: "ch",
  ш: "sh", щ: "sht", ъ: "a", ь: "y", ю: "yu", я: "ya", ѝ: "i", ё: "yo", э: "e", ы: "y", і: "i",
};

/** Latin letters that look like Cyrillic ones, typed by mistake in a Cyrillic name. */
const HOMOGLYPH_TO_CYR: Record<string, string> = {
  a: "а", c: "с", e: "е", o: "о", p: "р", x: "х", y: "у", k: "к", m: "м", t: "т", h: "н", b: "в",
};

/** Streamlined transliteration of one lower-case word; „-ия“ at the end is „-ia“ (чл. 4, ал. 2). */
export function transliterate(word: string): string {
  const w = word.endsWith("ия") ? `${word.slice(0, -2)}\u0000` : word;
  let out = "";
  for (const ch of w) out += ch === "\u0000" ? "ia" : (CYR[ch] ?? ch);
  return out;
}

/** Spelling variants folded to one form, after transliteration. */
function fold(latin: string): string {
  return latin
    .replace(/kh/g, "h")
    .replace(/tz/g, "ts")
    .replace(/ph/g, "f")
    .replace(/w/g, "v")
    .replace(/iy([au])/g, "y$1")
    .replace(/[ij]a/g, "ya")
    .replace(/[ij]u/g, "yu")
    .replace(/j/g, "y")
    .replace(/q/g, "k")
    .replace(/x/g, "ks");
}

/** A mostly-Cyrillic word with Latin look-alikes in it reads as Cyrillic. */
function deHomoglyph(word: string): string {
  const cyr = [...word].filter((c) => /\p{Script=Cyrillic}/u.test(c)).length;
  if (cyr === 0 || cyr === [...word].length) return word;
  return [...word].map((c) => HOMOGLYPH_TO_CYR[c] ?? c).join("");
}

/** The words of a name as Latin keys: lower case, letters only, transliterated, folded. */
export function nameKeys(name: string): string[] {
  return name
    .normalize("NFC")
    .toLowerCase()
    .split(/[^\p{L}]+/u)
    .filter(Boolean)
    .map((w) => fold(transliterate(deHomoglyph(w))));
}

/**
 * Whether `certName` names the person the register lists as `registerName`: every word of the
 * certificate's name in the register's name, in order, and at least two.
 */
export function namesMatch(certName: string, registerName: string): boolean {
  const want = nameKeys(certName);
  const have = nameKeys(registerName);
  if (want.length < 2) return false;
  let i = 0;
  for (const w of have) if (i < want.length && w === want[i]) i++;
  return i === want.length;
}

/**
 * Whether a register page's visible text lists `certName` close together: the certificate's
 * words in order, each within `gap` words of the previous one. For pages (like the bar
 * register's results) whose layout we read as text, not as fields.
 */
export function textListsName(text: string, certName: string, gap = 3): boolean {
  const want = nameKeys(certName);
  const have = nameKeys(text);
  if (want.length < 2) return false;
  for (let start = 0; start < have.length; start++) {
    if (have[start] !== want[0]) continue;
    let at = start;
    let ok = true;
    for (const w of want.slice(1)) {
      let found = -1;
      for (let j = at + 1; j <= Math.min(have.length - 1, at + gap); j++) {
        if (have[j] === w) {
          found = j;
          break;
        }
      }
      if (found < 0) {
        ok = false;
        break;
      }
      at = found;
    }
    if (ok) return true;
  }
  return false;
}

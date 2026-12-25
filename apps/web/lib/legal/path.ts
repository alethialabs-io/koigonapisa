// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Structural paths of Bulgarian legal provisions: the segment model from the schema,
 * the URL slug grammar (`chl-12a/al-3/t-2/b-v`) and the Bulgarian citation form
 * (`чл. 12а, ал. 3, т. 2, б. „в“`). A подбуква („гг“) is a letter segment under its буква with
 * both its letters, `{ t: "letter", n: 4, s: 4 }`: slug `b-gg`, label `б. „гг“`. An annex (приложение) is a
 * top-level step `{ t: "annex", n: 1 }` (slug `pril-1`, label `Приложение № 1`; the sole unnumbered one has n 0,
 * slug `pril`); inside it a раздел designated by its letter alone is `{ t: "section", n: 0, s: 2 }` (slug `razdel-b`,
 * label `раздел „Б“`). An annex that is a table has its columns `{ t: "col", n: 6 }` (slug `kol-6`, label
 * `колона 6`), its numbered rows as точки, its rows without a number `{ t: "row", n: 2 }` (slug `red-2`), and each
 * cell under its row (`pril/t-5/kol-6`). Pure and dependency-free so the demo-data generator can run it under plain Node type stripping.
 */

export type SegmentType =
  | "part"
  | "division"
  | "chapter"
  | "section"
  | "art"
  | "para"
  | "item"
  | "letter"
  | "sec"
  | "annex"
  | "row"
  | "col";
export type Zone = "dr" | "pr" | "zr" | "pzr" | "pdr" | "dzr";

export interface Seg {
  t: SegmentType;
  n: number;
  s?: number;
  zone?: Zone;
  /** Superscript on a stacked suffix (чл. 143я¹ → s: 30, sup: 1). */
  sup?: number;
}

/** The Bulgarian alphabet in order; index + 1 is the schema's suffix number (а = 1). */
export const BG_ALPHABET = [
  "а", "б", "в", "г", "д", "е", "ж", "з", "и", "й", "к", "л", "м", "н", "о", "п",
  "р", "с", "т", "у", "ф", "х", "ц", "ч", "ш", "щ", "ъ", "ь", "ю", "я",
] as const;

/**
 * Slug transliteration, one distinct Latin token per letter so slugs stay reversible: the
 * pipeline's table (legal/alphabet.py), ъ → `ax` and ь → `yx`, so that `aa` is the подбуква „аа“.
 */
const LATIN = [
  "a", "b", "v", "g", "d", "e", "zh", "z", "i", "y", "k", "l", "m", "n", "o", "p",
  "r", "s", "t", "u", "f", "h", "ts", "ch", "sh", "sht", "ax", "yx", "yu", "ya",
] as const;

const SLUG_PREFIX: Record<SegmentType, string> = {
  part: "chast",
  division: "dyal",
  chapter: "glava",
  section: "razdel",
  art: "chl",
  para: "al",
  item: "t",
  letter: "b",
  sec: "par",
  annex: "pril",
  row: "red",
  col: "kol",
};

const LABEL_PREFIX: Record<SegmentType, string> = {
  part: "част",
  division: "дял",
  chapter: "глава",
  section: "раздел",
  art: "чл.",
  para: "ал.",
  item: "т.",
  letter: "б.",
  sec: "§",
  annex: "Приложение",
  row: "ред",
  col: "колона",
};

export const ZONE_LABEL: Record<Zone, string> = {
  dr: "ДР",
  pr: "ПР",
  zr: "ЗР",
  pzr: "ПЗР",
  pdr: "ПДР",
  dzr: "ДЗР",
};

const ZONES: Zone[] = ["dr", "pr", "zr", "pzr", "pdr", "dzr"];

export function letterOf(index: number): string {
  return BG_ALPHABET[index - 1] ?? "";
}

export function latinOf(index: number): string {
  return LATIN[index - 1] ?? "";
}

/** Index (1-based) of a Bulgarian letter, 0 when it is not one. */
export function indexOfLetter(letter: string): number {
  return BG_ALPHABET.indexOf(letter.toLowerCase() as (typeof BG_ALPHABET)[number]) + 1;
}

function indexOfLatin(token: string): number {
  return LATIN.indexOf(token as (typeof LATIN)[number]) + 1;
}

/** `v` → б. „в“; `gg` → подбуква „гг“ (its two letters); null when it is neither. */
function letterStep(token: string): Seg | null {
  const n = indexOfLatin(token);
  if (n) return { t: "letter", n };
  const splits: Seg[] = [];
  for (let k = 1; k < token.length; k++) {
    const a = indexOfLatin(token.slice(0, k));
    const b = indexOfLatin(token.slice(k));
    if (a && b) splits.push({ t: "letter", n: a, s: b });
  }
  return splits.length === 1 ? splits[0]! : null;
}

/**
 * One segment as a slug step, exactly as the pipeline writes unit slugs (legal/paths.py):
 * `chl-12a`, `b-v`, `chl-143ya1` (чл. 143я¹), `chl-166_1` (чл. 166¹). A §'s zone is a step of
 * its own before it (`dr/par-1`), added by {@link pathSlug}.
 */
export function segmentSlug(seg: Seg): string {
  const prefix = SLUG_PREFIX[seg.t];
  if (seg.t === "letter") return `${prefix}-${latinOf(seg.n)}${seg.s ? latinOf(seg.s) : ""}`;
  if (seg.t === "annex" && !seg.n) return prefix; // the sole annex, "Приложение" without a number
  if (lettered(seg)) return `${prefix}-${latinOf(seg.s!)}`; // раздел „Б“: razdel-b
  const suffix = seg.s ? latinOf(seg.s) + (seg.sup ? String(seg.sup) : "") : seg.sup ? `_${seg.sup}` : "";
  return `${prefix}-${seg.n}${suffix}`;
}

/** Path → the slug the site serves it at (`/akt/{act}/{slug}`). */
export function pathSlug(path: Seg[]): string {
  return path.map((seg) => (seg.t === "sec" && seg.zone ? `${seg.zone}/${segmentSlug(seg)}` : segmentSlug(seg))).join("/");
}

// chl-143ya1 (canonical) and chl-143ya-1 (older form) both read as чл. 143я¹; par-1-dr (older form)
// as dr/par-1.
/** A част or раздел of an annex designated by its letter alone (раздел „Б“ = section 0/2). */
function lettered(seg: Seg): boolean {
  return (seg.t === "part" || seg.t === "section") && seg.n === 0 && !!seg.s;
}

const LETTERED_STEP_RE = /^(chast|razdel)-([a-z]+)$/;

const STEP_RE = /^([a-z]+)-(\d+)([a-z]*)(\d*)(?:-(\d+)|_(\d+))?(?:-([a-z]+))?$/;
const LETTER_STEP_RE = /^b-([a-z]+)$/;

/** Parse a slug back into segments. Returns null for anything that is not a valid path slug. */
export function parsePathSlug(slug: string): Seg[] | null {
  if (slug === "") return [];
  const out: Seg[] = [];
  let zone: Zone | undefined;
  for (const step of slug.split("/")) {
    if (ZONES.includes(step as Zone)) {
      if (zone) return null;
      zone = step as Zone;
      continue;
    }
    if (step === "pril") {
      if (zone) return null;
      out.push({ t: "annex", n: 0 });
      continue;
    }
    const head = LETTERED_STEP_RE.exec(step);
    if (head) {
      const s = indexOfLatin(head[2]!);
      if (!s || zone) return null;
      out.push({ t: head[1] === "chast" ? "part" : "section", n: 0, s });
      continue;
    }
    const letter = LETTER_STEP_RE.exec(step);
    if (letter) {
      const seg = letterStep(letter[1]!);
      if (!seg || zone) return null;
      out.push(seg);
      continue;
    }
    const m = STEP_RE.exec(step);
    if (!m) return null;
    const type = (Object.keys(SLUG_PREFIX) as SegmentType[]).find((k) => SLUG_PREFIX[k] === m[1]);
    if (!type || type === "letter") return null;
    const seg: Seg = { t: type, n: Number(m[2]) };
    if (m[3]) {
      const s = indexOfLatin(m[3]);
      if (!s) return null;
      seg.s = s;
    }
    const stacked = m[4] || m[5];
    if (m[4] && m[5]) return null;
    if (stacked) {
      // a superscript on a letter suffix (чл. 143я¹); `0` is not canonical
      if (!seg.s || Number(stacked) === 0) return null;
      seg.sup = Number(stacked);
    }
    if (m[6]) {
      // `_N` is a superscript straight on the number (чл. 166¹)
      if (seg.s || Number(m[6]) === 0) return null;
      seg.sup = Number(m[6]);
    }
    const tail = m[7] as Zone | undefined;
    if (tail && (type !== "sec" || !ZONES.includes(tail) || zone)) return null;
    if (zone && type !== "sec") return null;
    if (type === "sec" && (zone ?? tail)) seg.zone = (zone ?? tail)!;
    zone = undefined;
    out.push(seg);
  }
  return zone ? null : out;
}

const SUPERSCRIPT_DIGITS = "⁰¹²³⁴⁵⁶⁷⁸⁹";

/** 12 → "¹²" */
export function superscript(n: number): string {
  return String(n).replace(/\d/g, (d) => SUPERSCRIPT_DIGITS[Number(d)]!);
}

/** One segment in Bulgarian citation form: `чл. 12а`, `б. „в“`, `б. „гг“` (a подбуква), `§ 1`. */
export function segmentLabel(seg: Seg): string {
  if (seg.t === "letter") return `б. „${letterOf(seg.n)}${seg.s ? letterOf(seg.s) : ""}“`;
  if (seg.t === "annex" && !seg.n) return LABEL_PREFIX.annex;
  if (seg.t === "annex") return `${LABEL_PREFIX.annex} № ${seg.n}${seg.s ? letterOf(seg.s) : ""}`;
  if (lettered(seg)) return `${LABEL_PREFIX[seg.t]} „${letterOf(seg.s!).toUpperCase()}“`;
  const suffix = (seg.s ? letterOf(seg.s) : "") + (seg.sup ? superscript(seg.sup) : "");
  return `${LABEL_PREFIX[seg.t]} ${seg.n}${suffix}`;
}

/**
 * The citation form of a path, optionally followed by the act's short name:
 * `чл. 12а, ал. 3, т. 2, б. „в“ от ЗЗД`, `§ 1 от ДР на ЗПП`.
 */
export function pathLabel(path: Seg[], actShort?: string): string {
  const parts = path.map(segmentLabel).join(", ");
  const zone = path.find((s) => s.t === "sec")?.zone;
  if (!actShort) return zone ? `${parts} от ${ZONE_LABEL[zone]}` : parts;
  if (path.length === 0) return actShort;
  return zone ? `${parts} от ${ZONE_LABEL[zone]} на ${actShort}` : `${parts} от ${actShort}`;
}

export function sameSegment(a: Seg, b: Seg): boolean {
  return a.t === b.t && a.n === b.n && (a.s ?? 0) === (b.s ?? 0) && (a.sup ?? 0) === (b.sup ?? 0) && (a.zone ?? null) === (b.zone ?? null);
}

export function samePath(a: Seg[], b: Seg[]): boolean {
  return a.length === b.length && a.every((s, i) => sameSegment(s, b[i]!));
}

/** True when `prefix` is an ancestor-or-self of `path`. */
export function isPrefix(prefix: Seg[], path: Seg[]): boolean {
  return prefix.length <= path.length && prefix.every((s, i) => sameSegment(s, path[i]!));
}

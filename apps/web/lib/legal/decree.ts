// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * „Провери наказателно постановление“: find every provision a penalty decree cites, and check
 * each one on the date of the violation with the same rule as „Провери препратка“.
 *
 * Decrees cite in running prose: „нарушение на чл. 6, ал. 1 и ал. 2 от ЗДвП“, „на основание
 * чл. 183, ал. 1 вр. чл. 6, т. 1 от Закона за движението по пътищата“, „по чл. 53 от същия
 * закон“. The extractor reads those chains; the act named at the end of a chain applies to every
 * provision in it. Dates are found and classified (violation, decree); the violation date
 * decides the check, and a change by the decree date or by today is reported, since a later,
 * milder law can matter (чл. 3, ал. 2 ЗАНН).
 *
 * Pure: the dataset and "today" are passed in. The text is never stored. Tested in
 * tests/decree.test.ts.
 */

import type { DvIssue } from "@murtvi/schema";
import { parseBare, parseSegment, parseZone, type ActName } from "./citation";
import { actNames, checkParsed, checkUnit, fullAct, type CheckDataset, type CheckResult, type CheckVerdict } from "./check";
import type { Seg, SegmentType } from "./path";
import { isIsoDate } from "./timeline";

export const MAX_DECREE_CHARS = 20_000;

export type CitationRole = "violation" | "basis";

export interface DecreeCitation {
  /** Offsets of the whole chain in the normalised text. */
  start: number;
  end: number;
  /** The chain as written, e.g. „чл. 6, ал. 1 и ал. 2 от ЗДвП“. */
  raw: string;
  path: Seg[];
  act?: string;
  actText?: string;
  role?: CitationRole;
}

export type DateKind = "violation" | "decree" | "other";

export interface FoundDate {
  iso: string;
  kind: DateKind;
  /** The text around it, for the reader to confirm. */
  context: string;
  /** Named as the violation's own date („в нарушение от …“), not only near the facts. */
  strong?: boolean;
}

export interface LaterVerdict {
  when: "decree" | "today";
  date: string;
  verdict: CheckVerdict;
  /**
   * The provision stayed in force but its text was amended in between (round np-0, W6): the
   * issue that made the version in force on `date`. A milder new law can matter (чл. 3, ал. 2 ЗАНН).
   */
  amended?: DvIssue;
}

export interface DecreeLink {
  citation: DecreeCitation;
  /** How many times the decree cites this same provision. */
  count: number;
  result: CheckResult;
  /** The verdict on the decree date and today, when it differs from the one on the violation date. */
  later: LaterVerdict[];
}

export interface DecreeCheck {
  type: "decree";
  /** The day every link is checked on. */
  date: string;
  /** "guessed": no date was marked as the violation's; the earliest one before the decree was taken (round np-0, D5). */
  dateSource: "given" | "found" | "guessed" | "today";
  decreeDate?: string;
  dates: FoundDate[];
  links: DecreeLink[];
  /** „чл.“ / „§“ we could not read as a provision. */
  unread: Unread[];
  /** `unchecked`: a seeded act cited before its seed (#110), neither in order nor defective. */
  counts: { links: number; ok: number; defects: number; uncovered: number; unchecked: number; unresolved: number };
  asOf: string;
  truncated: boolean;
}

export type DecreeResult = { type: "empty" } | { type: "bad-date"; date: string } | { type: "no-citations"; dates: FoundDate[]; unread: Unread[] } | DecreeCheck;

// ── Text ──────────────────────────────────────────────────────────────────────

function fromRoman(r: string): number {
  const v: Record<string, number> = { I: 1, V: 5, X: 10 };
  let n = 0;
  for (let i = 0; i < r.length; i++) {
    const a = v[r[i]!]!;
    const b = v[r[i + 1] ?? ""] ?? 0;
    n += a < b ? -a : a;
  }
  return n;
}

/** Collapse whitespace and unify the dashes and quotes decrees are typed with. */
export function normaliseDecree(text: string): string {
  return (
    text
      .replace(/ /g, " ")
      .replace(/[‐‑‒–—]/g, "-")
      .replace(/\s+/g, " ")
      // Roman paragraph numbers: „ал. II“ → „ал. 2“.
      .replace(/(ал\.?\s*)([IVX]{1,5})(?![\p{L}\d])/gu, (_m, head: string, roman: string) => `${head}${fromRoman(roman)}`)
      // Glued keywords: „чл. 100ал.1“, „ал.1т.1“ → „чл. 100 ал.1“, „ал.1 т.1“.
      .replace(/(\d)(?=(?:ал|т|чл|б|пр|изр|предл)\.)/gu, "$1 ")
      // A letter suffix typed after a space: „чл. 209 а ал.1“, „чл. 68 Г от“, „чл. 210 в ЗЗП“ → „чл. 209а“ …
      // Lower-case „и“, „с“, „о“ are words, and „в“ is one unless an acronym follows.
      .replace(/((?:чл\.|член)\s*\d+)\s([а-яА-Я])(?=\s*(?:,|ал(?:\.|\s)|т\.|от\s|във?\s|вр\.|[А-Я][А-Яа-я]*[А-Я]|$))/gu, (m, head: string, letter: string, at: number, all: string) => {
        if (/^[исо]$/u.test(letter)) return m;
        if (letter === "в" && !/^\s*[А-Я][А-Яа-я]*[А-Я]/u.test(all.slice(at + m.length))) return m;
        return `${head}${letter.toLowerCase()}`;
      })
      .trim()
  );
}

const esc = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

/** Patterns that name a known act at the start of a string: its acronym or its (inflected) title. */
/**
 * One title word, with or without the definite article (round np-0, D2): decrees write
 * „Закона за движение по пътищата“ for „движението“ and „за данъка върху добавената стойност“
 * for „данък“. Short words (за, по, и, на) stay as written.
 */
export function withArticle(word: string): string {
  const w = word.toLowerCase();
  if (!/^\p{L}{4,}$/u.test(word)) return esc(word);
  const cap = (x: string) => (word[0] === word[0]!.toUpperCase() ? x[0]!.toUpperCase() + x.slice(1) : x);
  let m: RegExpMatchArray | null;
  if ((m = w.match(/^(.+)(?:ът|ят)$/u))) return `${cap(esc(m[1]!))}(?:ът|ят|а|я)?`;
  if ((m = w.match(/^(.+[оеи])(?:то|те)$/u))) return `${cap(esc(m[1]!))}(?:то|те)?`;
  if ((m = w.match(/^(.+[ая])та$/u))) return `${cap(esc(m[1]!))}(?:та)?`;
  if ((m = w.match(/^(.+[бвгджзклмнпрстфхцчшщ])та$/u))) return `${cap(esc(m[1]!))}(?:та)?`;
  if (/[бвгджзклмнпрстфхцчшщ]$/u.test(w)) return `${esc(word)}(?:а|ът|я|ят)?`;
  if (/[оеи]$/u.test(w)) return `${esc(word)}(?:то|те)?`;
  if (/[ая]$/u.test(w)) return `${esc(word)}(?:та)?`;
  return esc(word);
}

function actMatchers(acts: ActName[]): { slug: string; re: RegExp }[] {
  const out: { slug: string; re: RegExp }[] = [];
  for (const a of acts) {
    out.push({ slug: a.slug, re: new RegExp(`^${esc(a.short)}(?![\\p{L}\\d])`, "u") });
    const [head, ...words] = a.title.split(/\s+/u);
    const title = [
      esc(head!)
        .replace(/^Закон$/u, "Закона?")
        .replace(/^Кодекс$/u, "Кодекса?")
        .replace(/^Правилник$/u, "Правилника?")
        .replace(/^Наредба$/u, "Наредба(?:та)?"),
      ...words.map(withArticle),
    ].join("\\s+");
    out.push({ slug: a.slug, re: new RegExp(`^[„"“]?${title}(?![\\p{L}\\d])[“"”]?`, "iu") });
  }
  // Longest pattern first, so a title is not cut short by an acronym that prefixes it.
  return out.sort((x, y) => y.re.source.length - x.re.source.length);
}

// An unknown act: an acronym with at least two capitals (ЗДвП, ЗАНН, НК), or a title phrase.
const UNKNOWN_ACRONYM = /^([А-ЯЁ](?:[А-ЯЁа-яё]{0,5})?[А-ЯЁ][А-ЯЁа-яё]{0,3})(?![\p{L}\d])/u;
const TITLE_START = /^[„"“]?(?=(?:Закона?|Кодекса?|Наредба(?:та)?|Правилника?|Конституцията|Указа?|Решение(?:то)?|Тарифа(?:та)?|Регламента?|РЕГЛАМЕНТ)\s)/u;
// One word of a title: dots only inside numbers and dates („Н-18/13.12.2006“), or „г.“ after a year.
const TITLE_WORD = /\s*(\((?:ЕС|ЕО|ЕИО|Евратом)\)|(?:[^\s,;:()"“”„.]|\.(?=\d))+)(\.?)/uy;
// Words that end a title: the next clause has begun.
const TITLE_STOP = /^(?:вр|във|като|когато|който|която|които|с|със|е|са|не|му|ѝ|им|се|бил|била|\[…\]|…|\/.*)$|^(?:извършен|глоба|санкци|налож|издаде|състав)/u;
const TITLE_TAIL = /^(?:на|за|от|и|в|по|с|към)$/u;
const SAME_ACT =
  /^(?:(?:същия(?:т)?|посочения|цитирания|горепосочения)\s+(?:закон|кодекс|правилник)|(?:същата|посочената(?:\s+по[\s-]горе)?|цитираната|горепосочената)\s+наредба)(?![\p{L}])/iu;
const ACT_LEAD = /^\s*,?\s*(?:от|на|по)\s+/iu;

/** An act title not in the corpus, as written: up to the end of its noun phrase. */
function readTitle(s: string): { text: string; len: number } | null {
  const start = TITLE_START.exec(s);
  if (!start) return null;
  const words: { w: string; end: number }[] = [];
  TITLE_WORD.lastIndex = start[0].length;
  for (let m = TITLE_WORD.exec(s); m && words.length < 32; m = TITLE_WORD.exec(s)) {
    const w = m[1]!;
    if (words.length > 1 && TITLE_STOP.test(w)) break;
    // „… и глоба“, „… и Заповед №“: a conjunction that starts something else.
    if (words.length > 1 && w === "и") {
      const next = /^\s*(\S+)/u.exec(s.slice(m.index + m[0].length))?.[1] ?? "";
      // …or a verb („и наложил“).
      if (/^[А-ЯA-Z]/u.test(next) || /^(?:глоба|наказание|санкция|имуществена|чл\.)/u.test(next) || /[иа]л[аои]?$/u.test(next)) break;
    }
    // A dot ends the title, except „г.“ after a year or a date („2006 г.“, „13.12.06г.“).
    const keepsDot = m[2] === "." && (/\dг$/u.test(w) || (w === "г" && /\d$/u.test(words[words.length - 1]?.w ?? "")));
    words.push({ w: keepsDot ? `${w}.` : w, end: m.index + m[0].length - (m[2] && !keepsDot ? 1 : 0) });
    if (m[2] === "." && !keepsDot) break;
  }
  while (words.length > 1 && TITLE_TAIL.test(words[words.length - 1]!.w)) words.pop();
  if (words.length < 2) return null;
  const end = words[words.length - 1]!.end;
  return { text: s.slice(start[0].length, end).trim(), len: end };
}

interface ActRef {
  act?: string;
  actText?: string;
  same?: boolean;
  len: number;
}

function parseActRef(rest: string, matchers: { slug: string; re: RegExp }[]): ActRef | null {
  const lead = ACT_LEAD.exec(rest);
  const offset = lead ? lead[0].length : /^\s*/.exec(rest)![0].length;
  const s = rest.slice(offset);
  for (const { slug, re } of matchers) {
    const m = re.exec(s);
    if (m) return { act: slug, actText: m[0].replace(/^[„"“]|[“"”]$/g, ""), len: offset + m[0].length };
  }
  const same = SAME_ACT.exec(s);
  if (same && lead) return { same: true, actText: same[0], len: offset + same[0].length };
  // A title before an acronym: „РЕГЛАМЕНТ (ЕС) № …“ is all capitals but not an acronym.
  const title = readTitle(s);
  if (title) return { actText: title.text, len: offset + title.len };
  const ac = UNKNOWN_ACRONYM.exec(s);
  if (ac) return { actText: ac[1], len: offset + ac[0].length };
  return null;
}

// Between two provisions of one chain: „и“, „или“, a comma, or „във връзка с“ / „вр.“.
const LINK = /^(?:\s*,?\s*(?:във\s+връзка\s+с|във\s+вр\.?\s*(?:с\s+)?|вр\.?\s*(?:с\s+)?)\s*|\s*,\s*|\s+(?:и|или)\s+|\s+)/iu;
// Sentence and proposition qualifiers that refine a provision without naming a unit: skipped.
const QUALIFIER = /^\s*,?\s*(?:изр\.?|изречение|пр\.?|предл\.?|предложение|пар\.?)\s*(?:\d+|първо|второ|трето|последно)(?![\p{L}\d])/iu;
const RANGE = /^\s*(?:-|до)\s*/u;
const ROOTS: SegmentType[] = ["art", "sec"];
const MAX_RANGE = 30;

/** Read one chain of provisions from `pos`; returns its paths and where it ends. */
function readChain(t: string, pos: number): { paths: Seg[][]; end: number } | null {
  const first = parseSegment(t.slice(pos));
  if (!first || !ROOTS.includes(first.seg.t)) return null;
  const paths: Seg[][] = [];
  let cur: Seg[] = [first.seg];
  let end = pos + first.len;
  const emit = () => paths.push(cur.map((s) => ({ ...s })));
  for (;;) {
    const qual = QUALIFIER.exec(t.slice(end));
    if (qual) {
      end += qual[0].length;
      continue;
    }
    const rest = t.slice(end);
    // A range: „т. 1 - 3“, „чл. 5 до 7“.
    const range = RANGE.exec(rest);
    if (range) {
      const last = cur[cur.length - 1]!;
      const bare = parseBare(last.t, rest.slice(range[0].length));
      if (bare && !last.s && !bare.seg.s && bare.seg.n > last.n && bare.seg.n - last.n <= MAX_RANGE && last.t !== "letter") {
        for (let n = last.n; n < bare.seg.n; n++) {
          cur = [...cur.slice(0, -1), { ...last, n }];
          emit();
        }
        cur = [...cur.slice(0, -1), bare.seg];
        end += range[0].length + bare.len;
        continue;
      }
    }
    const link = LINK.exec(rest);
    if (!link) break;
    const after = rest.slice(link[0].length);
    const seg = parseSegment(after);
    if (seg) {
      // A deeper segment refines the current path („чл. 5, ал. 1“); anything else starts a new one.
      const at = ROOTS.includes(seg.seg.t) ? 0 : cur.findIndex((s) => s.t === seg.seg.t);
      if (at >= 0) {
        emit();
        cur = [...cur.slice(0, at), seg.seg];
      } else cur = [...cur, seg.seg];
      end += link[0].length + seg.len;
      continue;
    }
    // A bare sibling: „ал. 1 и 2“, „т. 1, 2 и 3“. Not after an article (it would read years).
    const last = cur[cur.length - 1]!;
    if (cur.length > 1 && /[,и]/u.test(link[0])) {
      const bare = parseBare(last.t, after);
      if (bare && (last.t === "letter" || bare.seg.n < 1000)) {
        emit();
        cur = [...cur.slice(0, -1), bare.seg];
        end += link[0].length + bare.len;
        continue;
      }
    }
    break;
  }
  emit();
  return { paths, end };
}

const START = /(?<![\p{L}\d])(?:чл\.|член|§)/giu;

function roleBefore(t: string, start: number): CitationRole | undefined {
  const before = t.slice(Math.max(0, start - 90), start).toLowerCase();
  const basis = Math.max(before.lastIndexOf("на основание"), before.lastIndexOf("санкци"), before.lastIndexOf("налага"));
  const violation = Math.max(before.lastIndexOf("наруш"), before.lastIndexOf("в нарушение"));
  if (basis < 0 && violation < 0) return undefined;
  return basis > violation ? "basis" : "violation";
}

/** A „чл.“ or „§“ we could not read as a provision: listed for the reader, never dropped. */
export interface Unread {
  at: number;
  raw: string;
}

/**
 * Every provision cited in `text` (already normalised), with the act each chain names. Starts
 * that do not read as a provision go to `unread` when given.
 */
export function extractCitations(t: string, acts: ActName[], unread?: Unread[]): DecreeCitation[] {
  const matchers = actMatchers(acts);
  const out: DecreeCitation[] = [];
  let consumed = 0;
  let lastAct: { act?: string; actText?: string } | undefined;
  for (const m of t.matchAll(START)) {
    const start = m.index!;
    if (start < consumed) continue;
    const chain = readChain(t, start);
    if (!chain) {
      const cut = t.length > start + 40;
      const raw = t.slice(start, start + 40);
      unread?.push({ at: start, raw: cut ? raw.replace(/\s+\S*$/u, "") : raw });
      continue;
    }
    let end = chain.end;
    let rest = t.slice(end);
    const zone = parseZone(rest);
    if (zone) {
      end += rest.length - zone.rest.length;
      rest = zone.rest;
    }
    const ref = parseActRef(rest, matchers);
    let act: { act?: string; actText?: string } | undefined;
    if (ref) {
      end += ref.len;
      act = ref.same ? lastAct : { ...(ref.act ? { act: ref.act } : {}), ...(ref.actText ? { actText: ref.actText } : {}) };
      if (!ref.same) lastAct = act;
    } else {
      // The act named before the article: „нарушение на КЗ чл. 483, ал. 1“.
      const before = /(?:^|[\s,(])([А-ЯЁ](?:[А-ЯЁа-яё]{0,5})?[А-ЯЁ][А-ЯЁа-яё]{0,3})\s*$/u.exec(t.slice(Math.max(0, start - 16), start));
      if (before && before[1] !== "НП" && before[1] !== "АУАН") {
        const known = matchers.find(({ re }) => re.test(before[1]!));
        act = known ? { act: known.slug, actText: before[1]! } : { actText: before[1]! };
      }
    }
    consumed = end;
    // ЗАНН's procedure (the act, the decree, its delivery) is never the violated rule or the
    // sanction, whatever words precede it (round np-0, W9).
    const role = act?.act === "zann" ? undefined : roleBefore(t, start);
    const raw = t.slice(start, end).trim();
    for (const path of chain.paths) {
      if (zone) for (const seg of path) if (seg.t === "sec") seg.zone = zone.zone;
      out.push({ start, end, raw, path, ...(act?.act ? { act: act.act } : {}), ...(act?.actText ? { actText: act.actText } : {}), ...(role ? { role } : {}) });
    }
  }
  return out;
}

// ── Dates ─────────────────────────────────────────────────────────────────────

const MONTHS = ["януари", "февруари", "март", "април", "май", "юни", "юли", "август", "септември", "октомври", "ноември", "декември"];
const NUM_DATE = /(?<!\d)(\d{1,2})\s?[./]\s?(\d{1,2})\s?[./]\s?(\d{4})(?!\d)/gu;
const WORD_DATE = new RegExp(`(?<!\\d)(\\d{1,2})\\s+(${MONTHS.join("|")})\\s+(\\d{4})(?!\\d)`, "giu");
const VIOLATION_CTX = /(?:извърш|наруш|на\s+дата|управлява|констатира|установ|около|час)/iu;
// Not `\bнп\b`: in JavaScript `\b` is ASCII-only, even with `u`, and never matches „НП“.
const DECREE_CTX = /(?:постановление|(?<![\p{L}\d])нп(?![\p{L}\d]))[^.]{0,40}$/iu;
const RECORD_CTX = /(?:АУАН|акт\s+(?:за|№)|съставен|връчен|получен)[^.]{0,60}$/iu;
// „На 10.01.2021 г. е нарушил …“, „… г. управлявал …“: the event follows the date.
const VIOLATION_AFTER = /^\s*(?:г\.?)?\s*,?[^.]{0,30}?(?:е\s+)?(?:нарушил|извършил|управлявал|допуснал)[аио]?(?![\p{L}])/iu;
const TIME_AFTER = /^\s*(?:г\.?)?\s*,?\s*(?:в|около|от)\s*\d{1,2}\s*[:.,]\s*\d{2}/u;
// The date of an act (an ordinance, an order) rather than of an event: „Наредба № Н-18/13.12.2006“.
const ACT_DATE_CTX = /(?:наредба|заповед|решение|закон|регламент|тарифа)[^.,;]{0,30}(?:\/|от)\s*$/iu;
// „в нарушение от 24.07.2018“, „нарушението, извършено на …“: the violation itself.
const STRONG_CTX = /(?:нарушение(?:то)?|извършено|извършил[аио]?|нарушил[аио]?)\s*,?\s*(?:извършено\s+)?(?:от|на)?\s*$/iu;
// A record drawn up on that date: „На 18.10.2019 г. … съставил акт“.
const RECORD_AFTER = /^[^.]{0,80}?(?:състав(?:ил|ила|ен|и)|АУАН|акт\s+за\s+установяване)/iu;

function iso(d: number, m: number, y: number): string | undefined {
  const s = `${y}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
  const dt = new Date(`${s}T00:00:00Z`);
  return isIsoDate(s) && dt.getUTCMonth() + 1 === m && dt.getUTCDate() === d && y >= 1879 && y <= 2100 ? s : undefined;
}

/** Every date in the text, classified by the words around it. */
export function findDates(t: string): FoundDate[] {
  const hits: { at: number; len: number; iso: string }[] = [];
  for (const m of t.matchAll(NUM_DATE)) {
    const v = iso(Number(m[1]), Number(m[2]), Number(m[3]));
    if (v) hits.push({ at: m.index!, len: m[0].length, iso: v });
  }
  for (const m of t.matchAll(WORD_DATE)) {
    const v = iso(Number(m[1]), MONTHS.indexOf(m[2]!.toLowerCase()) + 1, Number(m[3]));
    if (v) hits.push({ at: m.index!, len: m[0].length, iso: v });
  }
  hits.sort((a, b) => a.at - b.at);
  return hits.map((h) => {
    const before = t.slice(Math.max(0, h.at - 70), h.at);
    const after = t.slice(h.at + h.len, h.at + h.len + 30);
    const longAfter = t.slice(h.at + h.len, h.at + h.len + 90);
    const strong = STRONG_CTX.test(before);
    const kind: DateKind = DECREE_CTX.test(before)
      ? "decree"
      : ACT_DATE_CTX.test(before) || RECORD_CTX.test(before)
        ? "other"
        : strong
          ? "violation"
          : RECORD_AFTER.test(longAfter)
            ? "other"
            : TIME_AFTER.test(after) || VIOLATION_CTX.test(before) || VIOLATION_AFTER.test(after)
              ? "violation"
              : "other";
    const context = t.slice(Math.max(0, h.at - 50), Math.min(t.length, h.at + h.len + 25)).trim();
    return { iso: h.iso, kind, context, ...(strong && kind === "violation" ? { strong: true } : {}) };
  });
}

/** The violation date: the first one so marked, else the earliest date before the decree date. */
export function violationDate(dates: FoundDate[]): string | undefined {
  const decree = dates.find((d) => d.kind === "decree")?.iso;
  const ok = (d: FoundDate) => d.kind === "violation" && (!decree || d.iso <= decree);
  const marked = dates.find((d) => ok(d) && d.strong) ?? dates.find(ok);
  if (marked) return marked.iso;
  const earlier = dates.filter((d) => d.kind !== "decree" && (!decree || d.iso <= decree)).map((d) => d.iso).sort();
  return earlier[0];
}

// ── Check ─────────────────────────────────────────────────────────────────────

/**
 * One act written two ways is one act (round np-0, D3): an acronym in brackets stands for the
 * title („Закона за защита на потребителите (ЗЗП)“ = „ЗЗП“); otherwise case, quotes, the article,
 * „и за“/„и“ and spacing around „/“ do not matter.
 */
/**
 * Sentence and proposition qualifiers the decree wrote („изр. 2“, „пр. 2“, „предл. 1“): not units,
 * so not checked, but kept in the label so the report says what the decree cited (round np-0, D7).
 */
export function qualifiersOf(raw: string): string[] {
  const out: string[] = [];
  for (const m of raw.matchAll(/(?<![\p{L}])(изр|пр|предл)\.?\s*(\d+)/giu)) {
    const kind = m[1]!.toLowerCase() === "изр" ? "изр." : "пр.";
    const q = `${kind} ${m[2]}`;
    if (!out.includes(q)) out.push(q);
  }
  return out;
}

export function actKey(actText: string, aliases: Map<string, string> = new Map()): string {
  const acr = actText.match(/\(([А-ЯЁ][А-ЯЁа-яё]{1,9})\)\s*$/u)?.[1];
  if (acr) return acr.toLowerCase();
  const norm = actText
    .toLowerCase()
    .replace(/[„“"”]/gu, "")
    .replace(/\s*\/\s*/gu, "/")
    .replace(/\s+и\s+за\s+/gu, " и ")
    .replace(/^(закон|кодекс|правилник)а\b/u, "$1")
    .replace(/^наредбата\b/u, "наредба")
    .replace(/\s+/gu, " ")
    .trim();
  return aliases.get(norm) ?? norm;
}

const key = (c: DecreeCitation, aliases?: Map<string, string>) =>
  `${c.act ?? (c.actText ? actKey(c.actText, aliases) : "")}|${JSON.stringify(c.path)}`;

const MINOR = new Set(["за", "на", "и", "в", "по", "от", "с", "със", "към", "върху"]);
/** „Закона за защита на потребителите“ → „ЗЗП“: the first letters of its words, small ones left out. */
const initials = (title: string) =>
  title
    .split(/\s+/u)
    .filter((w) => w && !MINOR.has(w.toLowerCase()))
    .map((w) => w[0]!.toUpperCase())
    .join("");

/**
 * Titles that stand for an acronym the same decree uses: written with it in brackets, or with
 * initials that spell it („Закона за здравето“ and „ЗЗ“, „Закона за автомобилните превози“ and
 * „ЗАвПр“).
 */
function acronymAliases(citations: DecreeCitation[]): Map<string, string> {
  const out = new Map<string, string>();
  const acronyms = new Set<string>();
  for (const c of citations) {
    if (c.act || !c.actText) continue;
    const m = c.actText.match(/^(.*?)\s*\(([А-ЯЁ][А-ЯЁа-яё]{1,9})\)\s*$/u);
    if (m) out.set(actKey(m[1]!), m[2]!.toLowerCase());
    else if (/^[А-ЯЁ][А-ЯЁа-яё]{1,9}$/u.test(c.actText)) acronyms.add(c.actText);
  }
  for (const c of citations) {
    if (c.act || !c.actText || acronyms.has(c.actText) || !/^(?:Закона?|Кодекса?)\s/u.test(c.actText)) continue;
    const ini = initials(c.actText);
    const hit = [...acronyms].filter((a) => a.replace(/[а-яё]/gu, "") === ini);
    if (hit.length === 1) out.set(actKey(c.actText), hit[0]!.toLowerCase());
  }
  // a title the corpus knows („Закона за автомобилните превози“, an automatic act since its
  // 1999 base was cut from the ДВ issue PDF) and an acronym it does not („ЗАвПр“): the acronym
  // is that act, one row
  for (const c of citations) {
    if (!c.act || !c.actText || !/^(?:Закона?|Кодекса?)\s/u.test(c.actText)) continue;
    const ini = initials(c.actText);
    const hit = [...acronyms].filter((a) => a.replace(/[а-яё]/gu, "") === ini);
    if (hit.length === 1 && !out.has(actKey(hit[0]!))) out.set(actKey(hit[0]!), c.act);
  }
  return out;
}

/** What the extractor read from a decree. Built in the browser, so the text itself never leaves it. */
export interface DecreeReading {
  citations: DecreeCitation[];
  unread: Unread[];
  dates: FoundDate[];
  truncated: boolean;
}

/** Read a decree's citations and dates; null for empty text. Pure and cheap: runs client-side. */
export function readDecree(input: string, acts: ActName[]): DecreeReading | null {
  const truncated = input.length > MAX_DECREE_CHARS;
  const t = normaliseDecree(input.slice(0, MAX_DECREE_CHARS));
  if (!t) return null;
  const unread: Unread[] = [];
  const citations = extractCitations(t, acts, unread);
  return { citations, unread, dates: findDates(t), truncated };
}

/** A reading without the text around the dates: what the browser sends to the server. */
export function strippedReading(r: DecreeReading): DecreeReading {
  return { ...r, dates: r.dates.map(({ iso, kind, strong }) => ({ iso, kind, context: "", ...(strong ? { strong } : {}) })) };
}

const SEG_TYPES = new Set(["part", "division", "chapter", "section", "art", "para", "item", "letter", "sec", "annex", "row", "col"]);
const ZONES = new Set(["dr", "pr", "zr", "pzr", "pdr", "dzr"]);
const str = (v: unknown, max: number) => typeof v === "string" && v.length <= max;
const int = (v: unknown, max: number) => Number.isInteger(v) && (v as number) >= 0 && (v as number) <= max;

function validSeg(v: unknown): v is Seg {
  if (!v || typeof v !== "object") return false;
  const g = v as Record<string, unknown>;
  return (
    SEG_TYPES.has(g.t as string) &&
    int(g.n, 100_000) &&
    (g.s === undefined || int(g.s, 64)) &&
    (g.sup === undefined || int(g.sup, 1000)) &&
    (g.zone === undefined || ZONES.has(g.zone as string))
  );
}

/** Validate a reading posted by a client; an error message when it is malformed. */
export function parseReading(v: unknown): DecreeReading | string {
  if (!v || typeof v !== "object") return "`reading` must be an object.";
  const r = v as Record<string, unknown>;
  if (!Array.isArray(r.citations) || r.citations.length > 1000) return "`reading.citations` must be an array of at most 1000.";
  if (!Array.isArray(r.dates) || r.dates.length > 200) return "`reading.dates` must be an array of at most 200.";
  const citations: DecreeCitation[] = [];
  for (const c of r.citations as Record<string, unknown>[]) {
    if (!c || !Array.isArray(c.path) || c.path.length === 0 || c.path.length > 8 || !c.path.every(validSeg)) return "Malformed citation path.";
    if (!str(c.raw, 400) || (c.act !== undefined && !str(c.act, 80)) || (c.actText !== undefined && !str(c.actText, 200))) return "Malformed citation.";
    if (c.role !== undefined && c.role !== "violation" && c.role !== "basis") return "Malformed citation role.";
    citations.push({
      start: int(c.start, 1e6) ? (c.start as number) : 0,
      end: int(c.end, 1e6) ? (c.end as number) : 0,
      raw: c.raw as string,
      path: (c.path as Seg[]).map(({ t, n, s, sup, zone }) => ({ t, n, ...(s ? { s } : {}), ...(sup ? { sup } : {}), ...(zone ? { zone } : {}) })),
      ...(c.act ? { act: c.act as string } : {}),
      ...(c.actText ? { actText: c.actText as string } : {}),
      ...(c.role ? { role: c.role as CitationRole } : {}),
    });
  }
  const dates: FoundDate[] = [];
  for (const d of r.dates as Record<string, unknown>[]) {
    if (!d || !isIsoDate(d.iso as string) || !["violation", "decree", "other"].includes(d.kind as string)) return "Malformed date.";
    dates.push({ iso: d.iso as string, kind: d.kind as DateKind, context: "", ...(d.strong === true ? { strong: true } : {}) });
  }
  const unread = Array.isArray(r.unread)
    ? (r.unread as Record<string, unknown>[]).filter((u) => u && str(u.raw, 80)).slice(0, 200).map((u) => ({ at: int(u.at, 1e6) ? (u.at as number) : 0, raw: u.raw as string }))
    : [];
  return { citations, unread, dates, truncated: r.truncated === true };
}

/**
 * Check a pasted decree. `date` (YYYY-MM-DD) overrides the violation date found in the text;
 * with neither, today is used and said so.
 */
export function checkDecree(ds: CheckDataset, input: string, date: string | undefined, today: string): DecreeResult {
  const reading = readDecree(input, actNames(ds));
  return reading ? checkReading(ds, reading, date, today) : { type: "empty" };
}

/** Check what `readDecree` read, on the violation date (or `date`, or today). */
export function checkReading(ds: CheckDataset, reading: DecreeReading, date: string | undefined, today: string): DecreeResult {
  const { dates, citations, unread, truncated } = reading;
  const given = date?.trim();
  if (given && !isIsoDate(given)) return { type: "bad-date", date: given };
  const found = violationDate(dates);
  const d = given || found || today;
  const marked = dates.some((x) => x.kind === "violation" && (!dates.find((y) => y.kind === "decree") || x.iso <= dates.find((y) => y.kind === "decree")!.iso));
  const dateSource = given ? "given" : found ? (marked ? "found" : "guessed") : "today";
  const decreeDate = dates.find((x) => x.kind === "decree")?.iso;

  if (citations.length === 0) return { type: "no-citations", dates, unread };

  const byKey = new Map<string, DecreeLink>();
  const aliases = acronymAliases(citations);
  for (const c of citations) {
    const k = key(c, aliases);
    const seen = byKey.get(k);
    if (seen) {
      seen.count++;
      if (!seen.citation.role && c.role) seen.citation.role = c.role;
      continue;
    }
    // A client-sent act slug must name an act of this dataset; otherwise it is only words.
    const act = c.act && ds.acts.some((a) => a.summary.slug === c.act) ? c.act : undefined;
    const actText = c.actText ?? (act ? undefined : c.act);
    const parsed = { path: c.path, ...(act ? { act } : {}), ...(actText ? { actText } : {}) };
    const result = checkParsed(ds, c.raw, parsed, d);
    const later: LaterVerdict[] = [];
    if (result.type === "verdict") {
      const covered = fullAct(ds, result.act.slug)!;
      for (const [when, day] of [["decree", decreeDate], ["today", today]] as const) {
        if (!day || day <= d || later.some((l) => l.date === day)) continue;
        const then = checkUnit(covered, result.path, day);
        const prev = later[later.length - 1];
        const prevVersion = prev ? checkUnit(covered, result.path, prev.date).version : checkUnit(covered, result.path, d).version;
        if (then.verdict !== (prev?.verdict ?? result.verdict)) later.push({ when, date: day, verdict: then.verdict });
        else if (then.verdict === "ok" && then.version && prevVersion && then.version !== prevVersion && then.version.text !== prevVersion.text) {
          later.push({ when, date: day, verdict: then.verdict, ...(then.version.cause.dv ? { amended: then.version.cause.dv } : {}) });
        }
      }
    }
    byKey.set(k, { citation: c, count: 1, result, later });
  }
  const links = [...byKey.values()];
  const counts = { links: links.length, ok: 0, defects: 0, uncovered: 0, unchecked: 0, unresolved: 0 };
  for (const l of links) {
    if (l.result.type === "verdict") {
      if (l.result.verdict === "ok") counts.ok++;
      else counts.defects++;
    }
    else if (l.result.type === "uncovered") counts.uncovered++;
    else if (l.result.type === "before-seed") counts.unchecked++;
    else counts.unresolved++;
  }
  return { type: "decree", date: d, dateSource, ...(decreeDate ? { decreeDate } : {}), dates, links, unread, counts, asOf: ds.index.asOf, truncated };
}

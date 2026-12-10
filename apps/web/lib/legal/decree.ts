// SPDX-FileCopyrightText: 2026 Alethia Labs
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

import { parseBare, parseSegment, parseZone, type ActName } from "./citation";
import { actNames, checkParsed, checkUnit, type CheckDataset, type CheckResult, type CheckVerdict } from "./check";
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
}

export interface LaterVerdict {
  when: "decree" | "today";
  date: string;
  verdict: CheckVerdict;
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
  dateSource: "given" | "found" | "today";
  decreeDate?: string;
  dates: FoundDate[];
  links: DecreeLink[];
  counts: { links: number; ok: number; defects: number; uncovered: number; unresolved: number };
  asOf: string;
  truncated: boolean;
}

export type DecreeResult = { type: "empty" } | { type: "bad-date"; date: string } | { type: "no-citations"; dates: FoundDate[] } | DecreeCheck;

// ── Text ──────────────────────────────────────────────────────────────────────

/** Collapse whitespace and unify the dashes and quotes decrees are typed with. */
export function normaliseDecree(text: string): string {
  return text
    .replace(/ /g, " ")
    .replace(/[‐‑‒–—]/g, "-")
    .replace(/\s+/g, " ")
    .trim();
}

const esc = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

/** Patterns that name a known act at the start of a string: its acronym or its (inflected) title. */
function actMatchers(acts: ActName[]): { slug: string; re: RegExp }[] {
  const out: { slug: string; re: RegExp }[] = [];
  for (const a of acts) {
    out.push({ slug: a.slug, re: new RegExp(`^${esc(a.short)}(?![\\p{L}\\d])`, "u") });
    const title = esc(a.title)
      .replace(/^Закон(?=\s)/u, "Закона?")
      .replace(/^Кодекс(?=\s)/u, "Кодекса?")
      .replace(/^Правилник(?=\s)/u, "Правилника?")
      .replace(/^Наредба(?=\s)/u, "Наредба(?:та)?")
      .replace(/\s+/g, "\\s+");
    out.push({ slug: a.slug, re: new RegExp(`^[„"“]?${title}(?![\\p{L}\\d])[“"”]?`, "iu") });
  }
  // Longest pattern first, so a title is not cut short by an acronym that prefixes it.
  return out.sort((x, y) => y.re.source.length - x.re.source.length);
}

// An unknown act: an acronym with at least two capitals (ЗДвП, ЗАНН, НК), or a title phrase.
const UNKNOWN_ACRONYM = /^([А-ЯЁ](?:[А-ЯЁа-яё]{0,5})?[А-ЯЁ][А-ЯЁа-яё]{0,3})(?![\p{L}\d])/u;
const UNKNOWN_TITLE = /^[„"“]?((?:Закона?|Кодекса?|Наредба(?:та)?|Правилника?|Конституцията|Указа?|Решение(?:то)?)\s[^,.;:()"“”„]{1,160})/u;
const SAME_ACT = /^(?:същия(?:т)?\s+(?:закон|кодекс|правилник)|същата\s+наредба)(?![\p{L}])/iu;
const ACT_LEAD = /^\s*(?:от|на|по)\s+/iu;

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
  const ac = UNKNOWN_ACRONYM.exec(s);
  if (ac) return { actText: ac[1], len: offset + ac[0].length };
  if (lead) {
    const t = UNKNOWN_TITLE.exec(s);
    if (t) {
      // Stop before a conjunction that starts the next clause, and keep at most 14 words.
      const words = t[1]!.split(" ");
      const stop = words.findIndex((w, i) => i > 1 && /^(?:вр\.|във|като|когато|който|която|с|със)$/u.test(w));
      const kept = words.slice(0, Math.min(stop > 0 ? stop : words.length, 14)).join(" ").trim();
      return { actText: kept, len: offset + (t[0].length - t[1]!.length) + kept.length };
    }
  }
  return null;
}

// Between two provisions of one chain: „и“, „или“, a comma, or „във връзка с“ / „вр.“.
const LINK = /^(?:\s*,\s*|\s+(?:и|или)\s+|\s*,?\s*(?:във\s+връзка\s+с|във\s+вр\.?\s*(?:с\s+)?|вр\.?\s*(?:с\s+)?)\s*|\s+)/iu;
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

/** Every provision cited in `text` (already normalised), with the act each chain names. */
export function extractCitations(t: string, acts: ActName[]): DecreeCitation[] {
  const matchers = actMatchers(acts);
  const out: DecreeCitation[] = [];
  let consumed = 0;
  let lastAct: { act?: string; actText?: string } | undefined;
  for (const m of t.matchAll(START)) {
    const start = m.index!;
    if (start < consumed) continue;
    const chain = readChain(t, start);
    if (!chain) continue;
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
    }
    consumed = end;
    const role = roleBefore(t, start);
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
const DECREE_CTX = /(?:постановление|\bнп\b)[^.]{0,40}$/iu;
const RECORD_CTX = /(?:АУАН|акт\s+(?:за|№)|съставен|връчен|получен)[^.]{0,30}$/iu;
const TIME_AFTER = /^\s*(?:г\.?)?\s*,?\s*(?:в|около|от)\s*\d{1,2}\s*[:.]\s*\d{2}/u;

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
    const kind: DateKind = DECREE_CTX.test(before) ? "decree" : RECORD_CTX.test(before) ? "other" : TIME_AFTER.test(after) || VIOLATION_CTX.test(before) ? "violation" : "other";
    const context = t.slice(Math.max(0, h.at - 50), Math.min(t.length, h.at + h.len + 25)).trim();
    return { iso: h.iso, kind, context };
  });
}

/** The violation date: the first one so marked, else the earliest date before the decree date. */
export function violationDate(dates: FoundDate[]): string | undefined {
  const decree = dates.find((d) => d.kind === "decree")?.iso;
  const marked = dates.find((d) => d.kind === "violation" && (!decree || d.iso <= decree));
  if (marked) return marked.iso;
  const earlier = dates.filter((d) => d.kind !== "decree" && (!decree || d.iso <= decree)).map((d) => d.iso).sort();
  return earlier[0];
}

// ── Check ─────────────────────────────────────────────────────────────────────

const key = (c: DecreeCitation) => `${c.act ?? c.actText ?? ""}|${JSON.stringify(c.path)}`;

/**
 * Check a pasted decree. `date` (YYYY-MM-DD) overrides the violation date found in the text;
 * with neither, today is used and said so.
 */
export function checkDecree(ds: CheckDataset, input: string, date: string | undefined, today: string): DecreeResult {
  const truncated = input.length > MAX_DECREE_CHARS;
  const t = normaliseDecree(input.slice(0, MAX_DECREE_CHARS));
  if (!t) return { type: "empty" };
  const given = date?.trim();
  if (given && !isIsoDate(given)) return { type: "bad-date", date: given };
  const dates = findDates(t);
  const found = violationDate(dates);
  const d = given || found || today;
  const dateSource = given ? "given" : found ? "found" : "today";
  const decreeDate = dates.find((x) => x.kind === "decree")?.iso;

  const citations = extractCitations(t, actNames(ds));
  if (citations.length === 0) return { type: "no-citations", dates };

  const byKey = new Map<string, DecreeLink>();
  for (const c of citations) {
    const k = key(c);
    const seen = byKey.get(k);
    if (seen) {
      seen.count++;
      if (!seen.citation.role && c.role) seen.citation.role = c.role;
      continue;
    }
    const parsed = { path: c.path, ...(c.act ? { act: c.act } : {}), ...(c.actText ? { actText: c.actText } : {}) };
    const result = checkParsed(ds, c.raw, parsed, d);
    const later: LaterVerdict[] = [];
    if (result.type === "verdict") {
      const act = ds.acts.find((a) => a.summary.slug === result.act.slug)!;
      for (const [when, day] of [["decree", decreeDate], ["today", today]] as const) {
        if (!day || day <= d || later.some((l) => l.date === day)) continue;
        const v = checkUnit(act, result.path, day).verdict;
        if (v !== (later[later.length - 1]?.verdict ?? result.verdict)) later.push({ when, date: day, verdict: v });
      }
    }
    byKey.set(k, { citation: c, count: 1, result, later });
  }
  const links = [...byKey.values()];
  const counts = { links: links.length, ok: 0, defects: 0, uncovered: 0, unresolved: 0 };
  for (const l of links) {
    if (l.result.type === "verdict") {
      if (l.result.verdict === "ok") counts.ok++;
      else counts.defects++;
    }
    else if (l.result.type === "uncovered") counts.uncovered++;
    else counts.unresolved++;
  }
  return { type: "decree", date: d, dateSource, ...(decreeDate ? { decreeDate } : {}), dates, links, counts, asOf: ds.index.asOf, truncated };
}

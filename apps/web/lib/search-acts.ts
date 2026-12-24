// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Finding an act by what people call it: its abbreviation („ЗДвП“, „здвп“, „zdvp“, „ЗДПВ“ with a
 * typo), its title or the start of each of its words („закон за движ по път“), or a nickname
 * („Кодекса на труда“, „данъчния кодекс“, „конституцията“). In memory: ~360 acts. Pure.
 */

import { editDistance, fold, stem, toCyrillic, typoBudget } from "./search-text";

export interface ActEntry {
  slug: string;
  short: string;
  title: string;
  /** Automatic (not curated) acts rank after curated ones on a tie. */
  automatic?: boolean;
}

/**
 * Names people use for an act besides its abbreviation and title. Each is matched like a title:
 * every word typed must start a word of the name.
 */
export const NICKNAMES: Record<string, string[]> = {
  konstitutsiya: ["конституцията", "конституция", "основния закон"],
  nk: ["наказателния кодекс"],
  npk: ["наказателно процесуалния кодекс", "наказателнопроцесуален кодекс"],
  gpk: ["гражданския процесуален кодекс", "гражданско процесуален кодекс"],
  apk: ["административен процесуален кодекс", "административно процесуален кодекс"],
  dopk: ["данъчен процесуален кодекс", "данъчно осигурителния процесуален кодекс", "данъчния кодекс"],
  kt: ["кодекса на труда", "трудовия кодекс", "трудов кодекс"],
  kso: ["осигурителния кодекс", "кодекс за осигуряването"],
  kz: ["застрахователния кодекс", "кодекс за застраховането"],
  sk: ["семейния кодекс"],
  tz: ["търговския закон"],
  zzd: ["закона за задълженията", "задълженията и договорите"],
  zdvp: ["закона за движението", "закон за движение по пътищата", "пътния закон"],
  zdds: ["закона за ддс", "ддс", "закон за ддс"],
  ppzdds: ["правилника за ддс", "правилник за ддс"],
  zdfl: ["закона за данъците върху доходите", "данъка върху доходите", "закон за доходите на физическите лица", "здфл"],
  zkpo: ["корпоративния данък", "корпоративното облагане"],
  zop: ["обществените поръчки", "закона за поръчките"],
  ppzop: ["правилника за обществените поръчки"],
  zann: ["административните нарушения", "закона за наказанията"],
  zsv: ["съдебната власт"],
  zut: ["устройството на територията", "закона за територията"],
  zmvr: ["закона за мвр", "мвр"],
  zzo: ["здравното осигуряване"],
  zzdet: ["закрилата на детето"],
  zdsl: ["държавния служител", "държавната служба"],
  zsch: ["счетоводството", "счетоводния закон"],
  zmip: ["изпирането на пари", "закона срещу изпирането на пари"],
  zna: ["нормативните актове"],
  zppck: ["публичното предлагане", "ценните книжа"],
  zki: ["кредитните институции", "закона за банките"],
  zzlpspoin: ["закона за сигналите", "защита на сигнализиращите лица", "подаващи сигнали"],
  zvo: ["висшето образование"],
  zpuo: ["училищното образование", "закона за образованието"],
  zlz: ["лечебните заведения"],
  zz: ["закона за здравето"],
};

/** Words a name may contain that a person need not type. */
const FILLER = new Set(["за", "на", "и", "в", "по", "от", "с", "със", "към", "при", "до", "чрез", "срещу"]);

const WORD = /[\p{L}\d]+/gu;
const words = (s: string) => (fold(s).match(WORD) ?? []).filter((w) => !FILLER.has(w));

interface Prepared extends ActEntry {
  key: string;
  names: string[][];
  /** The title's words, stemmed: what a name query is matched against. */
  stems: string[][];
}

const prepared = new WeakMap<readonly ActEntry[], Prepared[]>();

function prepare(acts: readonly ActEntry[]): Prepared[] {
  let p = prepared.get(acts);
  if (!p) {
    p = acts.map((a) => {
      const names = [a.title, ...(NICKNAMES[a.slug] ?? [])].map(words);
      return { ...a, key: fold(a.short).replace(/[\s.()-]/g, ""), names, stems: names.map((n) => n.map(stem)) };
    });
    prepared.set(acts, p);
  }
  return p;
}

export interface ActMatch {
  act: ActEntry;
  /** 100 the abbreviation exactly, 90 the abbreviation with one typo or as a prefix, 50–80 the name. */
  score: number;
  /** How it matched, for the tests and the API. */
  by: "short" | "short-prefix" | "short-typo" | "short-word" | "slug" | "name" | "name-typo";
}

/** Whether a typed word starts a word of the name (or is it, inflected), allowing typos on long words. */
function wordScore(typed: string, typedStem: string, word: string, wordStem: string, cheap: boolean): number {
  if (word === typed || wordStem === typedStem) return 1;
  if (typed.length >= 2 && word.startsWith(typed)) return 0.9;
  if (typedStem.length >= 4 && wordStem.startsWith(typedStem)) return 0.85;
  const budget = typoBudget(typed.length);
  if (budget && editDistance(typedStem, wordStem, budget, cheap) <= budget) return 0.7;
  if (budget && typed.length >= 5 && editDistance(typed, word.slice(0, typed.length), 1, cheap) <= 1) return 0.65;
  return 0;
}

/** Score one name against the typed words: every typed word must meet a word of the name. */
function nameScore(typed: string[], typedStems: string[], name: string[], stems: string[], cheap: boolean): number {
  if (!typed.length || !name.length) return 0;
  let sum = 0;
  let last = -1;
  let inOrder = true;
  let fuzzy = false;
  for (let i = 0; i < typed.length; i++) {
    let best = 0;
    let at = -1;
    for (let j = 0; j < name.length; j++) {
      const s = wordScore(typed[i]!, typedStems[i]!, name[j]!, stems[j]!, cheap);
      if (s > best || (s === best && s > 0 && at <= last && j > last)) {
        best = s;
        at = j;
      }
    }
    if (!best) return 0;
    if (best < 0.8) fuzzy = true;
    if (at <= last) inOrder = false;
    last = at;
    sum += best;
  }
  // Coverage of the name: „закон за движението по пътищата“ beats „закон за движението“ less.
  const cover = typed.length / name.length;
  const start = typedStems[0] && wordScore(typed[0]!, typedStems[0], name[0]!, stems[0]!, cheap) > 0 ? 1 : 0;
  return (fuzzy ? 50 : 60) + 10 * (sum / typed.length) + 6 * Math.min(1, cover) + 3 * start + (inOrder ? 1 : 0);
}

/**
 * The acts a query names, best first. `q` may be in Latin letters. Stops at `limit`. A query of a
 * single letter matches nothing.
 */
export function matchActs(acts: readonly ActEntry[], q: string, limit = 8): ActMatch[] {
  const raw = q.trim();
  if (raw.length < 2) return [];
  const latin = /[a-z]/i.test(raw) && !/[а-я]/iu.test(raw);
  const cyr = latin ? toCyrillic(raw) : raw;
  const key = fold(cyr).replace(/[\s.()-]/g, "");
  const typed = words(cyr);
  const typedStems = typed.map(stem);
  const slugKey = fold(raw).replace(/\s+/g, "");
  const out: ActMatch[] = [];
  for (const a of prepare(acts)) {
    let m: ActMatch | undefined;
    if (a.key === key) m = { act: a, score: 100, by: "short" };
    else if (a.slug === slugKey) m = { act: a, score: 99, by: "slug" };
    else if (key.length >= 2 && a.key.startsWith(key) && typed.length === 1) m = { act: a, score: 90 - (a.key.length - key.length), by: "short-prefix" };
    else if (key.length >= 4 && typed.length === 1 && editDistance(key, a.key, 1, latin) <= 1) m = { act: a, score: 88, by: "short-typo" };
    // The abbreviation as one of a few words: „допк кодекс“, „кодекс на труда кт“.
    if (!m && typed.length > 1 && typed.length <= 4 && a.key.length >= 2 && typed.includes(a.key)) m = { act: a, score: 86, by: "short-word" };
    if (!m && typed.length) {
      let best = 0;
      for (let i = 0; i < a.names.length; i++) best = Math.max(best, nameScore(typed, typedStems, a.names[i]!, a.stems[i]!, latin) - (i ? 1 : 0));
      if (best) m = { act: a, score: best, by: best >= 60 ? "name" : "name-typo" };
    }
    if (m) out.push(m);
  }
  return out
    .sort((x, y) => y.score - x.score || Number(!!x.act.automatic) - Number(!!y.act.automatic) || x.act.short.length - y.act.short.length || x.act.title.length - y.act.title.length)
    .slice(0, limit);
}

/** The act a citation's act words name, when one clearly does (an abbreviation, a title, a nickname). */
export function resolveAct(acts: readonly ActEntry[], text: string): ActEntry | undefined {
  const t = text.replace(/^[\s,]*(?:от|на)\s+/iu, "").trim();
  if (!t) return undefined;
  const [best, second] = matchActs(acts, t, 2);
  if (!best) return undefined;
  if (best.by === "short" || best.by === "slug") return best.act;
  // A typo in the abbreviation, when no other act is one typo away; never a bare prefix.
  if (best.by === "short-typo") return second?.by === "short-typo" ? undefined : best.act;
  if (best.by === "short-prefix" || best.by === "short-word") return undefined;
  // A name: only when the name has been typed out and no other act comes as close.
  if (best.score >= 70 && (!second || best.score - second.score >= 2)) return best.act;
  return undefined;
}

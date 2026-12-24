// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * „Какво счупи ДВ“ (#71): a digest of what changed in the corpus, as an Atom feed and as a
 * Markdown text ready for a newsletter or a social post. Two kinds of entries, newest first:
 * a ДВ issue that changed an act (with how many provisions), and a finding (a reference that
 * broke, with the day it broke). Pure functions over the export.
 */

import type { Act, Finding } from "@murtvi/schema";
import { SITE_URL, formatDate, formatDv, localePath } from "./format";
import { issueKey } from "./legal/changes";
import { onePerRange } from "./buckets";
import { TIER_LABEL, VERDICT, trustBoundary, type Lang } from "./trust";

export interface DigestEntry {
  /** A ДВ issue; a finding that is not a signal; a range with a signal, once per range. */
  kind: "issue" | "finding" | "signal";
  id: string;
  /** The day it happened: the ДВ issue's date, or the day the reference broke. */
  date: string;
  title: string;
  summary: string;
  url: string;
}

const xml = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

/** Every entry dated on or after `since` (all when omitted), newest first, at most `limit`. */
export function digestEntries(acts: Pick<Act, "summary" | "timeline" | "findings">[], lang: Lang, opts: { since?: string; limit?: number; only?: Set<string> } = {}): DigestEntry[] {
  const L = lang === "bg";
  const out: DigestEntry[] = [];
  for (const act of acts) {
    if (opts.only && !opts.only.has(act.summary.slug)) continue;
    const short = act.summary.short;
    for (const e of act.timeline) {
      const n = e.units?.length ?? 0;
      out.push({
        kind: "issue",
        id: `issue:${act.summary.slug}:${issueKey(e.dv)}`,
        date: e.dv.date,
        title: L ? `${formatDv(e.dv, lang)} промени ${short}` : `${formatDv(e.dv, lang)} changed ${short}`,
        summary: [e.change, n ? (L ? `${n} разпоредби` : `${n} provisions`) : ""].filter(Boolean).join(" · "),
        url: `${SITE_URL}${localePath(lang, `/akt/${act.summary.slug}/izmenenia/${issueKey(e.dv)}`)}`,
      });
    }
    for (const f of act.findings) if (f.tier !== "signal") out.push(findingEntry(f, lang));
    for (const f of onePerRange(act.findings)) out.push({ ...findingEntry(f, lang), kind: "signal", id: `signal:${f.range ?? f.id}` });
  }
  return out
    .filter((e) => !opts.since || e.date >= opts.since)
    .sort((a, b) => b.date.localeCompare(a.date) || a.id.localeCompare(b.id))
    .slice(0, opts.limit ?? 100);
}

function findingEntry(f: Finding, lang: Lang): DigestEntry {
  const L = lang === "bg";
  const tb = trustBoundary(f.kind, f.tier, lang, Boolean(f.proof));
  return {
    kind: "finding",
    id: `finding:${f.id}`,
    date: f.brokenSince?.date ?? f.asOf,
    title: `${f.src.label} → ${f.tgt.label}: ${VERDICT[f.kind][lang]}`,
    summary: `${TIER_LABEL[f.tier][lang]}. ${L ? "Не работи от" : "Broken since"} ${formatDate(f.brokenSince?.date ?? f.asOf, lang)}. ${tb.proves} ${tb.doesNotProve}`,
    url: `${SITE_URL}${localePath(lang, `/nahodka/${f.id}`)}`,
  };
}

/** Atom 1.0 feed of the digest. `updated` is the dataset's generation time. */
export function atomFeed(entries: DigestEntry[], lang: Lang, updated: string): string {
  const L = lang === "bg";
  const self = `${SITE_URL}/${L ? "feed.xml" : "feed-en.xml"}`;
  const lines = [
    `<?xml version="1.0" encoding="utf-8"?>`,
    `<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="${lang}">`,
    `  <title>${xml(L ? "koigonapisa.bg: нови неработещи препратки" : "koigonapisa.bg: what the ДВ broke")}</title>`,
    `  <subtitle>${xml(L ? "Изменения в „Държавен вестник“ и неработещите препратки, които оставят." : "ДВ amendments and broken cross-references in Bulgarian law, checked with Lean.")}</subtitle>`,
    `  <id>${xml(self)}</id>`,
    `  <link rel="self" href="${xml(self)}"/>`,
    `  <link rel="alternate" href="${xml(`${SITE_URL}${localePath(lang, "/")}`)}"/>`,
    `  <updated>${xml(updated)}</updated>`,
    `  <author><name>Borislav Borisov</name></author>`,
    `  <rights>CC0-1.0</rights>`,
  ];
  for (const e of entries) {
    lines.push(
      `  <entry>`,
      `    <id>${xml(`${SITE_URL}/#${e.id}`)}</id>`,
      `    <title>${xml(e.title)}</title>`,
      `    <link href="${xml(e.url)}"/>`,
      `    <updated>${e.date}T00:00:00Z</updated>`,
      `    <category term="${e.kind}"/>`,
      `    <summary>${xml(e.summary)}</summary>`,
      `  </entry>`,
    );
  }
  lines.push(`</feed>`);
  return lines.join("\n") + "\n";
}

/** The digest as Markdown: a newsletter body, with a one-line post per new break at the end. */
/** The digest as Markdown; `audience` (e.g. a committee) heads it and its kit for journalists and MPs. */
export function digestMarkdown(entries: DigestEntry[], lang: Lang, since: string | undefined, audience?: { name: string; url: string }): string {
  const L = lang === "bg";
  const issues = entries.filter((e) => e.kind === "issue");
  const findings = entries.filter((e) => e.kind === "finding");
  const signals = entries.filter((e) => e.kind === "signal");
  const out = [`# ${L ? "Нови неработещи препратки" : "What the ДВ broke"}${since ? (L ? ` от ${formatDate(since, lang)}` : ` since ${formatDate(since, lang)}`) : ""}`, ""];
  if (audience) {
    out.push(
      L
        ? `За: ${audience.name} (${audience.url}). Актовете, чиито изменения минават през комисията: неработещите препратки в тях и измененията, които са ги оставили.`
        : `For: ${audience.name} (${audience.url}). The acts whose amendments go through this committee: broken references an amendment could fix, and the amendments that broke them.`,
      "",
    );
  }
  out.push(`## ${L ? "Неработещи препратки" : "Broken references"} (${findings.length})`, "");
  if (findings.length === 0) out.push(L ? "Няма нови." : "None new.", "");
  for (const e of findings) out.push(`- **${e.title}** — ${e.summary} ${e.url}`);
  if (signals.length) {
    out.push("", `## ${L ? "За проверка, всеки диапазон веднъж" : "Signals, each range once"} (${signals.length})`, "");
    out.push(L ? "Разпоредба в диапазон, чиито други разпоредби действат. Не се броят към неработещите препратки." : "A provision inside a range whose other members work: a reader still has somewhere to go. Not counted among the broken references.", "");
    for (const e of signals) out.push(`- ${e.title} — ${e.url}`);
  }
  out.push("", `## ${L ? "Изменения" : "Amendments"} (${issues.length})`, "");
  if (issues.length === 0) out.push(L ? "Няма." : "None.", "");
  for (const e of issues) out.push(`- [${e.title}](${e.url})${e.summary ? ` — ${e.summary}` : ""}`);
  if (findings.length) {
    out.push("", `## ${L ? "За социални мрежи" : "For social posts"}`, "");
    for (const e of findings) out.push(`> ${e.title}. ${L ? "Машинно проверено, със сверка в ДВ" : "Checked with Lean, verified against the ДВ"}: ${e.url}`, "");
  }
  return out.join("\n").trimEnd() + "\n";
}

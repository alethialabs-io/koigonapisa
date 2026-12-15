// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { Printer } from "lucide-react";
import { useTranslations } from "next-intl";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link } from "@/i18n/navigation";
import { formatDate, formatDv, localePath, SITE_URL } from "@/lib/format";
import type { CheckResult, CheckVerdict } from "@/lib/legal/check";
import { qualifiersOf, readDecree, strippedReading, type DecreeCheck, type DecreeLink, type DecreeReading, type DecreeResult } from "@/lib/legal/decree";
import { decreeFragment, readDecreeFragment } from "@/lib/legal/permalink";
import type { ActName } from "@/lib/legal/citation";
import { pathLabel } from "@/lib/legal/path";
import { checkTrustBoundary, type Lang } from "@/lib/trust";
import type { LaterVerdict, Unread } from "@/lib/legal/decree";
import { CopyButton } from "./copy-button";
import { StateMark, TierMark } from "./marks";

/**
 * „Провери наказателно постановление“. The decree is read here, in the browser: only the cited
 * provisions and the dates go to /api/v1/check-decree, never the text (it carries names and
 * addresses). Nothing is stored, on either side.
 */
/** `seeds`: a seeded act's first known day, by slug (#110), for the coverage line. */
export function DecreeBox({ lang, demo, acts, seeds = {} }: { lang: Lang; demo: boolean; acts: ActName[]; seeds?: Record<string, string> }) {
  const t = useTranslations("decree");
  const [text, setText] = useState("");
  const [date, setDate] = useState("");
  const [result, setResult] = useState<DecreeResult | undefined>();
  const [pending, setPending] = useState(false);
  const [failed, setFailed] = useState(false);
  const [fromLink, setFromLink] = useState(false);
  const abort = useRef<AbortController | null>(null);

  // A link to a check (#np=…) holds the citations and dates, never the decree: re-run it.
  useEffect(() => {
    const link = readDecreeFragment(window.location.hash);
    if (!link) return;
    void run(link.date ?? "", link.reading);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- once, on arrival
  }, []);

  async function run(d: string, linked?: DecreeReading) {
    abort.current?.abort();
    const reading = linked ?? readDecree(text, acts);
    if (!reading) {
      setResult({ type: "empty" });
      return;
    }
    setFromLink(Boolean(linked));
    if (linked && d) setDate(d);
    const ctrl = new AbortController();
    abort.current = ctrl;
    setPending(true);
    try {
      const res = await fetch("/api/v1/check-decree", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ reading: strippedReading(reading), ...(d ? { date: d } : {}) }),
        signal: ctrl.signal,
      });
      if (!res.ok) throw new Error(String(res.status));
      const r = ((await res.json()) as { result: DecreeResult }).result;
      // The server never saw the text around the dates; show the local reading's.
      setResult(r.type === "decree" || r.type === "no-citations" ? { ...r, dates: reading.dates } : r);
      if (r.type === "decree") window.history.replaceState(null, "", `#${decreeFragment({ ...r, dates: reading.dates })}`);
      setFailed(false);
    } catch (e) {
      if ((e as Error).name !== "AbortError") setFailed(true);
    } finally {
      if (abort.current === ctrl) setPending(false);
    }
  }

  function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    void run(date);
  }

  function pickDate(d: string) {
    setDate(d);
    void run(d);
  }

  return (
    <div>
      <form onSubmit={onSubmit} aria-labelledby="decree-h" className="print:hidden">
        <label className="block">
          <span className="vx-eyebrow">{t("label")}</span>
          <textarea
            name="text"
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder={t("placeholder")}
            rows={10}
            maxLength={40000}
            spellCheck={false}
            autoComplete="off"
            className="vx-clamp mt-1.5 block w-full resize-y border border-input bg-background p-3 text-[14px] leading-relaxed outline-none focus-visible:border-text-primary"
          />
        </label>
        <p className="mt-1.5 text-[12px] text-text-tertiary">{t("privacy")}</p>
        <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-end">
          <label className="sm:w-52">
            <span className="vx-eyebrow">{t("dateLabel")}</span>
            <input
              name="date"
              type="date"
              value={date}
              onChange={(e) => setDate(e.target.value)}
              aria-describedby="decree-date-hint"
              className="vx-clamp mt-1.5 block h-11 w-full border border-input bg-background px-3 font-mono text-[13px] tabular outline-none focus-visible:border-text-primary"
            />
          </label>
          <button
            type="submit"
            disabled={!text.trim() || pending}
            className="vx-clamp inline-flex h-11 items-center justify-center bg-primary px-5 text-[14px] font-medium text-primary-foreground hover:bg-primary/90 disabled:opacity-50"
          >
            {pending ? t("checking") : t("submit")}
          </button>
        </div>
        <p id="decree-date-hint" className="mt-1.5 text-[12px] text-text-tertiary">{t("dateHint")}</p>
      </form>
      <div className="mt-6" aria-live="polite" aria-busy={pending}>
        {failed ? <p className="text-[13px] text-text-secondary" role="alert">{t("error")}</p> : null}
        {result ? (
          <div className={pending ? "opacity-60 transition-opacity" : undefined}>
            {fromLink ? <p className="mb-3 text-[13px] text-text-secondary print:hidden">{t("fromLink")}</p> : null}
            <DecreeResultView result={result} lang={lang} demo={demo} onDate={fromLink ? undefined : pickDate} acts={acts} seeds={seeds} />
          </div>
        ) : null}
      </div>
    </div>
  );
}

function UnreadList({ unread }: { unread: Unread[] }) {
  const t = useTranslations("decree");
  if (unread.length === 0) return null;
  return (
    <div className="mt-4 text-[13px]">
      <p className="vx-eyebrow">{t("unread", { count: unread.length })}</p>
      <p className="mt-1 text-text-secondary">{t("unreadDetail")}</p>
      <ul className="mt-1.5 space-y-0.5 font-mono text-[12px] text-text-secondary">
        {unread.map((u) => (
          <li key={u.at}>{u.raw}…</li>
        ))}
      </ul>
    </div>
  );
}

function verdictWord(t: ReturnType<typeof useTranslations>, v: CheckVerdict) {
  return t(`verdict.${v}`);
}

function linkLabel(l: DecreeLink): string {
  const r = l.result;
  const q = qualifiersOf(l.citation.raw);
  if (r.type === "verdict") return q.length ? `${r.label} (${q.join(", ")})` : r.label;
  const act = l.citation.actText ? ` от ${l.citation.actText}` : "";
  return `${pathLabel(l.citation.path)}${act}`;
}

/** „Редакция в сила от … до …“, and a warning when we rebuilt it only in part. */
function versionLine(v: { from: string; to?: string; partial?: boolean }, t: ReturnType<typeof useTranslations>, lang: Lang): string {
  const span = v.to ? t("versionSpan", { from: formatDate(v.from, lang), to: formatDate(v.to, lang) }) : t("versionFrom", { from: formatDate(v.from, lang) });
  return v.partial ? `${span}. ${t("versionPartial")}` : span;
}

/** „ГПК, ЗАНН (от 31.10.2025), …“: a seeded act is checked only from its seed (round np-0, W7). */
function coverageActs(acts: ActName[], seeds: Record<string, string>, t: ReturnType<typeof useTranslations>, lang: Lang): string {
  return acts.map((a) => (seeds[a.slug] ? `${a.short} (${t("seedFrom", { date: formatDate(seeds[a.slug]!, lang) })})` : a.short)).join(", ");
}

/** A later day: the verdict changed, or the provision stayed in force with its text amended. */
function laterLine(x: LaterVerdict, t: ReturnType<typeof useTranslations>, tc: ReturnType<typeof useTranslations>, lang: Lang): string {
  const at = { date: formatDate(x.date, lang), when: t(`when.${x.when}`) };
  if (x.amended) return t("laterAmended", { ...at, dv: formatDv(x.amended, lang) });
  return t("later", { ...at, verdict: verdictWord(tc, x.verdict) });
}

/** The plain-text report, for pasting into an objection or a letter to a lawyer. */
function reportText(r: DecreeCheck, t: ReturnType<typeof useTranslations>, tc: ReturnType<typeof useTranslations>, lang: Lang, acts: ActName[], seeds: Record<string, string> = {}, decreeNo = ""): string {
  const lines = [t("reportTitle"), ...(decreeNo ? [t("decreeNo", { no: decreeNo })] : []), t("checkedOn", { date: formatDate(r.date, lang) }), ""];
  for (const l of r.links) {
    const res = l.result;
    let line = `• ${linkLabel(l)}: `;
    if (res.type === "verdict") {
      line += verdictWord(tc, res.verdict);
      if (res.version) line += ` — ${versionLine(res.version, t, lang)}`;
      if (res.source) line += ` (${res.source.role === "version" ? t("versionSource") : t("actSource")} ${formatDv(res.source.dv, lang)}${res.source.url ? `, ${res.source.url}` : ""})`;
      if (res.kernel?.agrees) line += ` [Lean: ${res.kernel.theorem}]`;
      if (res.finding) line += ` ${SITE_URL}/nahodka/${res.finding.id}`;
      for (const x of l.later) line += `; ${laterLine(x, t, tc, lang)}`;
      if (!res.kernel?.agrees && !res.finding) line += ` [${tc("uncertified")}]`;
    } else if (res.type === "uncovered") line += t("uncovered");
    else if (res.type === "before-seed") line += res.reason === "unknown-unit" ? t("unknownUnit") : t("beforeSeed", { from: formatDate(res.knownFrom, lang) });
    else if (res.type === "no-act") line += t("noAct");
    else if (res.type === "ambiguous") line += t("ambiguous");
    lines.push(line);
  }
  if (r.unread.length) lines.push("", `${t("unread", { count: r.unread.length })}: ${r.unread.map((u) => `${u.raw}…`).join("; ")}`);
  if (acts.length) lines.push("", t("coverage", { acts: coverageActs(acts, seeds, t, lang) }), t("dataAsOf", { date: formatDate(r.asOf, lang) }));
  lines.push("", t("disclaimer"), t("reportFooter"));
  return lines.join("\n");
}

function LinkRow({ link, lang }: { link: DecreeLink; lang: Lang }) {
  const t = useTranslations("decree");
  const tc = useTranslations("check");
  const tt = useTranslations("tier");
  const r: CheckResult = link.result;
  const meta = (
    <span className="font-mono text-[11.5px] text-text-tertiary">
      {link.citation.role ? t(`role.${link.citation.role}`) : null}
      {link.citation.role && link.count > 1 ? " · " : null}
      {link.count > 1 ? t("times", { count: link.count }) : null}
    </span>
  );
  if (r.type !== "verdict") {
    const note =
      r.type === "uncovered"
        ? t("uncovered")
        : r.type === "before-seed"
          ? r.reason === "unknown-unit"
            ? t("unknownUnit")
            : t("beforeSeed", { from: formatDate(r.knownFrom, lang) })
          : r.type === "no-act"
            ? t("noAct")
            : r.type === "ambiguous"
              ? t("ambiguous")
              : "";
    return (
      <li className="py-4" data-verdict={r.type}>
        <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
          <StateMark state="signal" label="" />
          <span className="font-medium">{linkLabel(link)}</span>
          {meta}
        </div>
        <p className="mt-1 text-[13.5px] text-text-secondary">{note}</p>
        {r.type === "ambiguous" ? (
          <ul className="mt-1 text-[13px]">
            {r.candidates.map((c) => (
              <li key={c.href}>
                <Link href={c.href} className="mc-link">{c.label}</Link>
              </li>
            ))}
          </ul>
        ) : null}
      </li>
    );
  }
  const ok = r.verdict === "ok";
  const tb = checkTrustBoundary(r, lang);
  return (
    <li className="py-4" data-verdict={r.verdict}>
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <StateMark state={ok ? "ok" : r.finding && r.tier !== "signal" ? "defect" : "signal"} label="" />
        <Link href={r.href} className="mc-link font-medium">{linkLabel(link)}</Link>
        {meta}
      </div>
      <p className="mt-1 text-[14px]">{verdictWord(tc, r.verdict)}</p>
      {r.version ? <p className="mt-0.5 text-[12.5px] text-text-secondary">{versionLine(r.version, t, lang)}</p> : null}
      {qualifiersOf(link.citation.raw).length ? <p className="mt-0.5 text-[12.5px] text-text-tertiary">{t("qualifierNote")}</p> : null}
      <div className="mt-1.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-[12.5px] text-text-secondary">
        {r.finding ? <TierMark tier={r.tier} label={tt(r.tier)} /> : null}
        {r.kernel?.agrees ? (
          <span>
            {tc("kernelChecked")}{" "}
            <code className="font-mono text-[11.5px]" title={`${r.kernel.lemma} · Lean ${r.kernel.lean}`}>{r.kernel.theorem}</code>
          </span>
        ) : r.finding ? null : (
          <span>{tc("uncertified")}</span>
        )}
        {r.source ? (
          <span>
            {r.source.role === "version" ? t("versionSource") : t("actSource")}{" "}
            {r.source.url ? (
              <a href={r.source.url} className="mc-link" rel="noopener nofollow">{formatDv(r.source.dv, lang)}</a>
            ) : (
              formatDv(r.source.dv, lang)
            )}
          </span>
        ) : null}
      </div>
      {link.later.length ? (
        <div className="mt-2 border-l border-border-strong pl-3 text-[13px]">
          {link.later.map((x) => (
            <p key={x.when}>{laterLine(x, t, tc, lang)}</p>
          ))}
          <p className="mt-1 text-[12.5px] text-text-tertiary">{t("laterNote")}</p>
        </div>
      ) : null}
      <p className="mt-2 text-[12px] text-text-tertiary">{tb.proves}</p>
      <p className="mt-0.5 text-[12px] text-text-tertiary">{tb.doesNotProve}</p>
    </li>
  );
}

export function DecreeResultView({ result, lang, demo, onDate, acts = [], seeds = {} }: { result: DecreeResult; lang: Lang; demo?: boolean; onDate?: (d: string) => void; acts?: ActName[]; seeds?: Record<string, string> }) {
  const t = useTranslations("decree");
  const tc = useTranslations("check");
  // printed-only: kept in this component, never in the permalink, storage or a request (#50 W12)
  const [decreeNo, setDecreeNo] = useState("");
  if (result.type === "empty") return <p className="text-[13px] text-text-secondary">{t("empty")}</p>;
  if (result.type === "bad-date") return <p className="text-[13px] text-text-secondary">{t("badDate")}</p>;
  if (result.type === "no-citations") {
    return (
      <div className="mc-panel p-5" role="status">
        <p className="text-[16px] font-medium tracking-tight">{t("noCitations")}</p>
        <p className="mt-2 text-[14px] text-text-secondary">{t("noCitationsDetail")}</p>
        <UnreadList unread={result.unread} />
      </div>
    );
  }
  const r = result;
  const source = r.dateSource === "given" ? t("dateGiven") : r.dateSource === "found" ? t("dateFound") : r.dateSource === "guessed" ? t("dateGuessed") : t("dateToday");
  const lean = r.links.map((l) => (l.result.type === "verdict" ? l.result.kernel?.lean : undefined)).find(Boolean);
  const no = decreeNo.trim();
  return (
    <article className="mc-panel p-5 print:border-0 print:p-0" aria-labelledby="decree-result-h">
      <header className="mb-4 hidden border-b border-border pb-3 print:block">
        <p className="text-[18px] font-medium">{t("reportTitle")}</p>
        {no ? <p className="mt-1 text-[14px]">{t("decreeNo", { no })}</p> : null}
        <p className="mt-1 font-mono text-[11px] text-text-secondary">
          {t("printedFrom", { date: formatDate(new Date().toISOString().slice(0, 10), lang) })} · {t("dataAsOf", { date: formatDate(r.asOf, lang) })}
          {lean ? ` · Lean ${lean}` : ""}
        </p>
        <p className="mt-1 break-all font-mono text-[10px] text-text-tertiary">
          {t("permalink")}: {SITE_URL}{localePath(lang, "/proveri/np")}#{decreeFragment(r)}
        </p>
      </header>
      <h2 id="decree-result-h" className="text-[17px] font-medium tracking-tight">
        {t("checkedOn", { date: formatDate(r.date, lang) })}
      </h2>
      <p className="mt-1 text-[13px] text-text-secondary">
        {source}
        {r.decreeDate ? ` · ${t("decreeDate", { date: formatDate(r.decreeDate, lang) })}` : ""}
      </p>
      <p className="mt-3 font-mono text-[12px] tabular text-text-secondary">{t("summary", r.counts)}</p>
      {r.dates.length > 1 && onDate ? (
        <details className="mt-3 text-[13px] print:hidden">
          <summary className="cursor-pointer text-text-secondary">{t("datesFound")}</summary>
          <ul className="mt-2 space-y-1.5">
            {r.dates.map((d, i) => (
              <li key={`${d.iso}-${i}`} className="flex flex-wrap items-baseline gap-x-3">
                <span className="font-mono tabular">{formatDate(d.iso, lang)}</span>
                <span className="font-mono text-[11px] uppercase tracking-[0.08em] text-text-tertiary">{t(`dateKind.${d.kind}`)}</span>
                <span className="text-text-tertiary">…{d.context}…</span>
                {d.iso !== r.date ? (
                  <button type="button" className="mc-link" onClick={() => onDate(d.iso)}>{t("useDate")}</button>
                ) : null}
              </li>
            ))}
          </ul>
        </details>
      ) : null}
      <ul className="mt-2 divide-y divide-border">
        {r.links.map((l) => (
          <LinkRow key={`${l.citation.act ?? l.citation.actText ?? ""}-${JSON.stringify(l.citation.path)}`} link={l} lang={lang} />
        ))}
      </ul>
      <UnreadList unread={r.unread} />
      {r.truncated ? <p className="mt-3 text-[12.5px] text-text-tertiary">{t("truncated")}</p> : null}
      {r.date > r.asOf ? <p className="mt-3 text-[12.5px] text-text-tertiary">{tc("afterAsOf", { date: formatDate(r.asOf, lang) })}</p> : null}
      <p className="mt-4 rounded-[var(--radius-md)] border border-border-strong bg-surface-sunken p-3 text-[13px]">{t("disclaimer")}</p>
      {acts.length ? (
        <p className="mt-3 text-[12.5px] text-text-tertiary">
          {t("coverage", { acts: coverageActs(acts, seeds, t, lang) })}{" "}
          <Link href="/pokritie" className="mc-link print:hidden">{t("coverageLink")}</Link>
          <span className="hidden print:inline">{SITE_URL}{localePath(lang, "/pokritie")}</span>
        </p>
      ) : null}
      <label className="mt-4 block max-w-sm text-[13px] print:hidden">
        <span className="text-text-secondary">{t("decreeNoLabel")}</span>
        <input
          type="text"
          value={decreeNo}
          onChange={(e) => setDecreeNo(e.target.value.slice(0, 80))}
          autoComplete="off"
          spellCheck={false}
          className="vx-clamp mt-1 block h-9 w-full border border-input bg-transparent px-3 font-mono text-[13px]"
        />
        <span className="mt-1 block text-[12px] text-text-tertiary">{t("decreeNoHint")}</span>
      </label>
      <div className="mt-4 flex flex-wrap gap-3 print:hidden">
        <CopyButton text={reportText(r, t, tc, lang, acts, seeds, no)} label={t("copy")} done={t("copied")} failed={t("copyFailed")} />
        <CopyButton text={`${SITE_URL}${localePath(lang, "/proveri/np")}#${decreeFragment(r)}`} label={t("copyLink")} done={t("copied")} failed={t("copyFailed")} />
        <button
          type="button"
          onClick={() => window.print()}
          className="vx-clamp inline-flex h-9 items-center gap-2 border border-input px-3.5 text-[13px] font-medium hover:bg-surface-muted"
        >
          <Printer className="size-4" aria-hidden="true" />
          {t("print")}
        </button>
      </div>
      {demo ? <p className="mt-3 font-mono text-[11px] uppercase tracking-[0.08em] text-text-tertiary">{tc("demo")}</p> : null}
    </article>
  );
}

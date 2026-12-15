// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { useTranslations } from "next-intl";
import { Link } from "@/i18n/navigation";
import { formatDate, formatDv } from "@/lib/format";
import type { CheckResult, CoveredAct } from "@/lib/legal/check";
import { ZONE_LABEL } from "@/lib/legal/path";
import { checkTrustBoundary, type Lang } from "@/lib/trust";
import { StateMark, TierMark } from "./marks";

function CoveredList({ acts, lang }: { acts: CoveredAct[]; lang: Lang }) {
  const t = useTranslations("check");
  return (
    <div className="mt-4">
      <p className="vx-eyebrow">{t("covered", { count: acts.length })}</p>
      <ul className="mt-2 space-y-1 text-[13.5px]">
        {acts.map((a) => (
          <li key={a.slug}>
            <Link href={`/akt/${a.slug}`} className="mc-link font-medium">{a.short}</Link>{" "}
            <span className="text-text-secondary">{lang === "en" ? (a.titleEn ?? a.title) : a.title}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Notice({ title, children }: { title: string; children?: React.ReactNode }) {
  return (
    <div className="mc-panel p-5" role="status">
      <p className="text-[16px] font-medium tracking-tight">{title}</p>
      {children}
    </div>
  );
}

/** The answer to „Провери препратка“: verdict, tier, trust boundary, link, ДВ source. */
export function CheckResultView({ result, lang, demo }: { result: CheckResult; lang: Lang; demo?: boolean }) {
  const t = useTranslations("check");
  const tt = useTranslations("tier");
  const td = useTranslations("decree");
  if (result.type === "empty") return null;
  const demoNote = demo ? <p className="mt-3 font-mono text-[11px] uppercase tracking-[0.08em] text-text-tertiary">{t("demo")}</p> : null;

  if (result.type === "unparsed") {
    return (
      <Notice title={t("unparsed")}>
        <p className="mt-2 text-[14px] text-text-secondary">{t("unparsedDetail")}</p>
      </Notice>
    );
  }
  if (result.type === "bad-date") return <Notice title={t("badDate")} />;
  if (result.type === "no-act") {
    const example = `${result.label} от ${result.covered[0]?.short ?? "ЗЗД"}`;
    return (
      <Notice title={t("noAct")}>
        <p className="mt-2 text-[14px] text-text-secondary">{t("noActDetail", { example })}</p>
        <CoveredList acts={result.covered} lang={lang} />
      </Notice>
    );
  }
  if (result.type === "uncovered") {
    return (
      <Notice title={t("uncovered")}>
        <p className="mt-1 font-mono text-[12px] text-text-tertiary">
          {result.label} · {result.actText}
        </p>
        <p className="mt-3 text-[14px] text-text-secondary">{t("uncoveredDetail", { act: result.actText })}</p>
        <CoveredList acts={result.covered} lang={lang} />
        {demoNote}
      </Notice>
    );
  }
  if (result.type === "ambiguous") {
    return (
      <Notice title={t("ambiguous")}>
        <p className="mt-2 text-[14px] text-text-secondary">{t("ambiguousDetail")}</p>
        <ul className="mt-2 space-y-1 text-[14px]">
          {result.candidates.map((c) => (
            <li key={c.href}>
              <Link href={c.href} className="mc-link">{c.label}</Link>
            </li>
          ))}
        </ul>
      </Notice>
    );
  }
  if (result.type === "before-seed") {
    return (
      <Notice title={t(result.reason === "unknown-unit" ? "unknownUnit" : "beforeSeed")}>
        <p className="mt-1 font-mono text-[12px] text-text-tertiary">{result.label}</p>
        <p className="mt-3 text-[14px] text-text-secondary">
          {t(result.reason === "unknown-unit" ? "unknownUnitDetail" : "beforeSeedDetail", { act: result.act.short, from: formatDate(result.knownFrom, lang) })}
        </p>
        <p className="mt-3 text-[14px]">
          <Link href={result.href} className="mc-link">{t("beforeSeedLink", { from: formatDate(result.knownFrom, lang) })}</Link>
        </p>
        {demoNote}
      </Notice>
    );
  }

  const r = result;
  const ok = r.verdict === "ok";
  const tb = checkTrustBoundary(r, lang);
  const linkText = r.finding ? t("openFinding") : r.href.split("?")[0]!.split("/").length > 3 ? t("openProvision") : t("openAct");
  const split = (s: string) => [s.slice(0, s.indexOf(":") + 1), s.slice(s.indexOf(":") + 1)] as const;
  return (
    <article className="mc-panel p-5" aria-live="polite" data-verdict={r.verdict}>
      <div className="flex flex-wrap items-center gap-3">
        <StateMark state={ok ? "ok" : r.finding && r.tier !== "signal" ? "defect" : "signal"} label="" />
        <p className="text-[17px] font-medium tracking-tight">{t(`verdict.${r.verdict}`)}</p>
      </div>
      <p className="mt-1 font-mono text-[12px] tabular text-text-secondary">
        {r.label} · {t("onDate", { date: formatDate(r.date, lang) })}
      </p>
      <div className="mt-3 flex flex-wrap items-center gap-3">
        {/* A tier belongs to a certified finding. An uncertified answer, "ok" included, gets no tier mark:
            Сигнал means "suspected defect", which would mislabel an in-order citation. */}
        {r.finding ? <TierMark tier={r.tier} label={tt(r.tier)} /> : null}
        <span className="text-[12.5px] text-text-secondary">
          {r.finding ? `${t("certified")} · ${r.finding.id}` : r.kernel?.agrees ? t("kernelChecked") : t("uncertified")}
        </span>
        {r.kernel?.agrees ? (
          <code className="font-mono text-[11.5px] text-text-secondary" title={`${r.kernel.lemma} · Lean ${r.kernel.lean}`}>
            {r.kernel.theorem}
          </code>
        ) : null}
      </div>
      {r.text ? <p className="mc-text mt-3 line-clamp-3 border-l border-border pl-3 text-[13.5px] text-text-secondary">{r.text}</p> : null}
      {r.version ? (
        <p className="mt-2 text-[12.5px] text-text-secondary">
          {r.version.to
            ? td("versionSpan", { from: formatDate(r.version.from, lang), to: formatDate(r.version.to, lang) })
            : td("versionFrom", { from: formatDate(r.version.from, lang) })}
          {r.version.partial ? `. ${td("versionPartial")}` : null}
        </p>
      ) : null}

      <section className="mt-4 rounded-[var(--radius-md)] border border-border-strong bg-surface-sunken p-3" aria-label={t("trust")}>
        {[tb.proves, tb.doesNotProve].map((s) => {
          const [head, rest] = split(s);
          return (
            <p key={head} className="text-[13px] first:mt-0 mt-1">
              <strong className="font-medium">{head}</strong>
              {rest}
            </p>
          );
        })}
      </section>

      <div className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-2 text-[13px]">
        <Link href={r.href} className="mc-link font-medium">{linkText}</Link>
        {r.source ? (
          <span className="text-text-secondary">
            {r.source.role === "version" ? t("sourceVersion", { dv: "" }) : t("sourceAct", { dv: "" })}
            {r.source.url ? (
              <a href={r.source.url} className="mc-link" rel="noopener nofollow">{formatDv(r.source.dv, lang)}</a>
            ) : (
              formatDv(r.source.dv, lang)
            )}
          </span>
        ) : null}
      </div>
      {r.zoneAssumed ? <p className="mt-3 text-[12.5px] text-text-tertiary">{t("zoneAssumed", { zone: ZONE_LABEL[r.zoneAssumed] })}</p> : null}
      {r.date > r.asOf ? <p className="mt-3 text-[12.5px] text-text-tertiary">{t("afterAsOf", { date: formatDate(r.asOf, lang) })}</p> : null}
      {demoNote}
    </article>
  );
}

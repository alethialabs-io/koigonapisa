// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Container } from "@/components/marks";
import { Link } from "@/i18n/navigation";
import { DELIBERATE_RULE, allDeliberate, indexHeadline, totalsHeadline } from "@/lib/buckets";
import { DCOLS, coveredRow, denominatorRow, FINE_QUEUE, heldBackRows, notBuilt } from "@/lib/coverage";
import { getActsLight, getConsolidation, getIndex } from "@/lib/data";
import { formatDate, localePath } from "@/lib/format";
import type { Lang } from "@/lib/trust";

type Params = Promise<{ locale: string }>;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "coverage" });
  return { title: t("title"), description: t("lede"), alternates: { canonical: localePath(locale as Lang, "/pokritie") } };
}

/** „Покритие“: what the checkers vouch for, how each act was rebuilt, and what comes next. */
export default async function CoveragePage({ params }: { params: Params }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const lang = locale as Lang;
  const t = await getTranslations("coverage");
  const index = getIndex();
  const rows = index.acts.map((a) => coveredRow(a, getConsolidation(a.slug))).sort((x, y) => x.short.localeCompare(y.short, "bg"));
  const covered = new Set(rows.map((r) => r.short));
  const queue = FINE_QUEUE.filter((q) => !covered.has(q.short));
  const dv = (i?: { year: number; number: number }) => (i ? t("dvIssue", { number: i.number, year: i.year }) : "—");
  const tk = await getTranslations("kind");
  const dens = index.acts.map(denominatorRow).sort((x, y) => x.short.localeCompare(y.short, "bg"));
  const tot = index.totals;
  const head = indexHeadline(index);
  const auto = index.totalsAutomatic;
  const autoHead = auto ? totalsHeadline(auto) : undefined;
  const held = heldBackRows(index.heldBack);
  const never = notBuilt(index.heldBack);
  const deliberate = allDeliberate(getActsLight());
  const n = (v?: number) => (v === undefined ? "—" : v.toLocaleString("bg-BG"));
  return (
    <Container className="py-14">
      <h1 className="text-[length:var(--text-display-sm)]">{t("title")}</h1>
      <p className="mt-3 max-w-2xl text-text-secondary">{t("lede")}</p>
      <p className="mt-2 font-mono text-[12px] tabular text-text-tertiary">{t("asOf", { date: formatDate(index.asOf, lang), count: rows.length })}</p>

      <div className="mt-10 overflow-x-auto">
        <table className="w-full min-w-[720px] border-collapse text-left text-[13.5px]">
          <thead className="sticky top-0 bg-background">
            <tr className="border-b border-border-strong">
              {(["act", "source", "complete", "steps", "findings"] as const).map((h) => (
                <th key={h} scope="col" className={`vx-eyebrow py-2 pr-4 font-normal ${h === "steps" || h === "findings" ? "text-right" : ""}`}>
                  {t(`col.${h}`)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.slug} className="border-b border-border align-top">
                <td className="py-3 pr-4">
                  <Link href={`/akt/${r.slug}`} className="mc-link font-medium">{r.short}</Link>
                  <span className="block text-[12.5px] text-text-secondary">{r.title}</span>
                  {r.annexesNotModelled ? <span className="mt-1 block text-[12px] text-text-tertiary">{t("annexesNotModelled")}</span> : null}
                </td>
                <td className="py-3 pr-4">
                  {r.source === "dv" ? (
                    t("fromDv", { issue: dv(r.promulgated) })
                  ) : r.source === "unknown" ? (
                    <>
                      {t("fromAmendments", { issue: dv(r.unknownFrom) })}
                      <span className="block text-[12px] text-text-tertiary">{t("unknownCap")}</span>
                    </>
                  ) : (
                    <>
                      {t("fromSeed", { publisher: r.seed?.publisher ?? "—", issue: dv(r.seed?.through) })}
                      <span className="block text-[12px] text-text-tertiary">{t("seedCap")}</span>
                    </>
                  )}
                </td>
                <td className="py-3 pr-4 font-mono text-[12.5px] tabular">{r.completeThrough ? formatDate(r.completeThrough, lang) : "—"}</td>
                <td className="py-3 pr-4 text-right font-mono text-[12.5px] tabular">{r.steps.toLocaleString("bg-BG")}</td>
                <td className="py-3 pr-4 text-right font-mono text-[12.5px] tabular">
                  {r.findings > 0 ? <Link href={`/akt/${r.slug}#findings`} className="mc-link">{r.findings}</Link> : <span className="text-text-tertiary">0</span>}
                </td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr className="border-t border-border-strong font-mono text-[12.5px] tabular">
              <th scope="row" colSpan={3} className="py-3 pr-4 text-left font-sans text-[13px] font-medium">{t("total", { count: rows.length })}</th>
              <td className="py-3 pr-4 text-right">{rows.reduce((n, r) => n + r.steps, 0).toLocaleString("bg-BG")}</td>
              <td className="py-3 pr-4 text-right">{rows.reduce((n, r) => n + r.findings, 0)}</td>
            </tr>
          </tfoot>
        </table>
      </div>
      <p className="mt-3 max-w-3xl text-[12.5px] text-text-tertiary">{t("completeNote")}</p>

      {held.length || never.beforeHtml || never.noBase ? (
        <>
          <h2 id="held-back" className="mt-14 scroll-mt-20 text-xl tracking-tight">{t("heldBack")}</h2>
          <div className="mt-4 overflow-x-auto">
            <table className="w-full max-w-4xl border-collapse text-left text-[13.5px]" data-held-back={held.length}>
              <thead>
                <tr className="border-b border-border-strong">
                  <th scope="col" className="vx-eyebrow py-2 pr-4 font-normal">{t("col.act")}</th>
                  <th scope="col" className="vx-eyebrow py-2 pr-4 font-normal">{t("heldReason")}</th>
                </tr>
              </thead>
              <tbody>
                {held.map((h) => (
                  <tr key={h.short + h.title} className="border-b border-border align-top">
                    <td className="py-2.5 pr-4">
                      <span className="font-medium">{h.short}</span>
                      <span className="block text-[12.5px] text-text-secondary">{h.title}</span>
                    </td>
                    <td className="py-2.5 pr-4">{h.reason[lang]}</td>
                  </tr>
                ))}
                {never.beforeHtml ? (
                  <tr className="border-b border-border">
                    <td className="py-2.5 pr-4 font-medium">{t("lawsCount", { count: never.beforeHtml })}</td>
                    <td className="py-2.5 pr-4">{t("beforeHtml")}</td>
                  </tr>
                ) : null}
                {never.noBase ? (
                  <tr className="border-b border-border">
                    <td className="py-2.5 pr-4 font-medium">{t("lawsCount", { count: never.noBase })}</td>
                    <td className="py-2.5 pr-4">{t("noBase")}</td>
                  </tr>
                ) : null}
              </tbody>
            </table>
          </div>
        </>
      ) : null}

      <h2 id="denominators" className="mt-14 text-xl tracking-tight">{t("denominators")}</h2>
      <p className="mt-2 max-w-3xl text-[14px] text-text-secondary">{t("denominatorsText")}</p>
      <div className="mt-4 overflow-x-auto">
        <table className="w-full min-w-[880px] border-collapse text-left text-[13px]" data-denominators>
          <thead>
            <tr className="border-b border-border-strong">
              {DCOLS.map((h) => (
                <th key={h} scope="col" className={`vx-eyebrow py-2 pr-3 font-normal ${h === "act" ? "" : "text-right"}`}>{t(`dcol.${h}`)}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {dens.map((d) => (
              <tr key={d.slug} className="border-b border-border font-mono tabular">
                <td className="py-2 pr-3 font-sans"><Link href={`/akt/${d.slug}`} className="mc-link">{d.short}</Link></td>
                <td className="py-2 pr-3 text-right">{n(d.extracted)}</td>
                <td className="py-2 pr-3 text-right">{n(d.inScope)}</td>
                <td className="py-2 pr-3 text-right">{n(d.checked)}</td>
                <td className="py-2 pr-3 text-right">{n(d.outside)}</td>
                <td className="py-2 pr-3 text-right">{n(d.wholeAct)}</td>
                <td className="py-2 pr-3 text-right">{d.steps === undefined ? "—" : t("failedOf", { failed: n(d.failedSteps), steps: n(d.steps) })}</td>
                <td className="py-2 pr-3 text-right">{d.defects}</td>
                <td className="py-2 pr-3 text-right">{d.signals}</td>
                <td className="py-2 pr-3 text-right">{d.deliberate ? <a href="#deliberate" className="mc-link">{d.deliberate}</a> : 0}</td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr className="border-t border-border-strong font-mono tabular">
              <th scope="row" className="py-2 pr-3 text-left font-sans font-medium">{t(auto ? "totalCurated" : "total", { count: tot.acts })}</th>
              <td className="py-2 pr-3 text-right">{n(tot.extracted)}</td>
              <td className="py-2 pr-3 text-right">{n(tot.inScope)}</td>
              <td className="py-2 pr-3 text-right">{n(tot.checked)}</td>
              <td className="py-2 pr-3 text-right">{n(tot.outside)}</td>
              <td className="py-2 pr-3 text-right">{n(tot.wholeAct)}</td>
              <td className="py-2 pr-3 text-right">{tot.steps === undefined ? "—" : t("failedOf", { failed: n(tot.failedSteps), steps: n(tot.steps) })}</td>
              <td className="py-2 pr-3 text-right">{head.defects}</td>
              <td className="py-2 pr-3 text-right">{head.signals}</td>
              <td className="py-2 pr-3 text-right">{head.deliberate}</td>
            </tr>
            {auto && autoHead ? (
              <tr className="font-mono tabular">
                <th scope="row" className="py-2 pr-3 text-left font-sans font-medium">{t("totalAutomatic", { count: auto.acts })}</th>
                <td className="py-2 pr-3 text-right">{n(auto.extracted)}</td>
                <td className="py-2 pr-3 text-right">{n(auto.inScope)}</td>
                <td className="py-2 pr-3 text-right">{n(auto.checked)}</td>
                <td className="py-2 pr-3 text-right">{n(auto.outside)}</td>
                <td className="py-2 pr-3 text-right">{n(auto.wholeAct)}</td>
                <td className="py-2 pr-3 text-right">{auto.steps === undefined ? "—" : t("failedOf", { failed: n(auto.failedSteps), steps: n(auto.steps) })}</td>
                <td className="py-2 pr-3 text-right">{autoHead.defects}</td>
                <td className="py-2 pr-3 text-right">{autoHead.signals}</td>
                <td className="py-2 pr-3 text-right">{autoHead.deliberate}</td>
              </tr>
            ) : null}
          </tfoot>
        </table>
      </div>

      <h2 id="deliberate" className="mt-14 scroll-mt-20 text-xl tracking-tight">{t("deliberateTitle")}</h2>
      <p className="mt-2 max-w-3xl text-[14px] text-text-secondary">{t("deliberateText")}</p>
      {deliberate.length ? (
        <ol className="mt-4 max-w-4xl divide-y divide-border border-y border-border" data-deliberate={deliberate.length}>
          {deliberate.map((d) => (
            <li key={d.reference} className="py-2.5 text-[13.5px]">
              <p>
                <span className="mr-2 font-medium">{d.short}</span>
                <Link href={`/akt/${d.src.act}/${d.src.slug}`} className="mc-link">{d.src.label}</Link>
                <span className="text-text-tertiary"> → </span>
                {d.tgt.label}
                <span className="ml-2 text-text-tertiary">„{d.quote}“</span>
              </p>
              <p className="mt-0.5 text-[12.5px] text-text-secondary">{tk(d.kind)} · {DELIBERATE_RULE[d.rule][lang]}. {d.reason[lang]}</p>
            </li>
          ))}
        </ol>
      ) : (
        <p className="mt-3 text-[13px] text-text-tertiary">{t("deliberateNone")}</p>
      )}

      <h2 className="mt-14 text-xl tracking-tight">{t("outside")}</h2>
      <p className="mt-2 max-w-2xl text-[14px] text-text-secondary">{t("outsideText")}</p>

      <h2 className="mt-14 text-xl tracking-tight">{t("next")}</h2>
      <p className="mt-2 max-w-2xl text-[14px] text-text-secondary">{t("nextText")}</p>
      <ol className="mt-4 max-w-3xl divide-y divide-border border-y border-border text-[13.5px]">
        {queue.map((q, i) => (
          <li key={q.title} className="flex flex-wrap items-baseline gap-x-4 py-2.5">
            <span className="w-6 font-mono text-[12px] tabular text-text-tertiary">{i + 1}</span>
            <span className="w-14 font-medium">{q.short}</span>
            <span className="flex-1">{q.title}</span>
            <span className="text-[12.5px] text-text-secondary">{q.fines}</span>
          </li>
        ))}
      </ol>
      <p className="mt-6 text-[14px]">
        <Link href="/proveri/np" className="mc-link font-medium">{t("toChecker")}</Link>
      </p>
    </Container>
  );
}

// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import type { ReactNode } from "react";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { FilterForm } from "@/components/filter-form";
import { HashToQuery } from "@/components/hash-to-query";
import { FilterSelect, FilterText, ListTitle, Pagination, SectionTabs } from "@/components/list-ui";
import { Container } from "@/components/marks";
import { Link } from "@/i18n/navigation";
import { DELIBERATE_RULE, allDeliberate, indexHeadline, totalsHeadline } from "@/lib/buckets";
import { DCOLS, coveredRow, denominatorRow, FINE_QUEUE, heldBackRows, notBuilt } from "@/lib/coverage";
import { getActsLight, getConsolidation, getIndex } from "@/lib/data";
import { formatDate, localePath } from "@/lib/format";
import {
  PROBLEMS,
  actFilterQuery,
  committeeOptions,
  filterActsBy,
  hrefWith,
  isFiltered,
  one,
  pageParam,
  paginate,
  parseActFilter,
  promulgationYears,
  type RawQuery,
} from "@/lib/list-query";
import type { Lang } from "@/lib/trust";

type Params = Promise<{ locale: string }>;

const VIEWS = ["izvor", "znamenateli", "umishleni"] as const;
type View = (typeof VIEWS)[number];

/** Applied steps per act, read once per process: the export changes only with a deploy. */
const STEPS = new Map<string, number>();
function stepsOf(slug: string): number {
  let n = STEPS.get(slug);
  if (n === undefined) {
    n = getConsolidation(slug)?.steps?.length ?? 0;
    STEPS.set(slug, n);
  }
  return n;
}

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "coverage" });
  return { title: t("title"), description: t("lede"), alternates: { canonical: localePath(locale as Lang, "/pokritie") } };
}

/**
 * „Покритие“: what the checkers vouch for, act by act, in three views of the same filtered acts
 * (where the text comes from, the denominators, the deliberate references), then the acts held
 * back and what comes next (docs/DESIGN.md).
 */
export default async function CoveragePage({ params, searchParams }: { params: Params; searchParams: Promise<RawQuery> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const lang = locale as Lang;
  const raw = await searchParams;
  const t = await getTranslations("coverage");
  const tk = await getTranslations("kind");
  const tl = await getTranslations("list");
  const tn = await getTranslations("nav");
  const index = getIndex();
  const all = index.acts;

  const izgled = one(raw.izgled);
  const view: View = (VIEWS as readonly string[]).includes(izgled) ? (izgled as View) : "izvor";
  const filter = parseActFilter(raw);
  const viewQ = view === "izvor" ? {} : { izgled: view };
  const query = { ...actFilterQuery(filter), ...viewQ };
  const matched = filterActsBy(all, filter).sort((x, y) => x.short.localeCompare(y.short, "bg"));
  const matchedSlugs = new Set(matched.map((a) => a.slug));
  const page = pageParam(raw);
  const path = localePath(lang, "/pokritie");
  const proven = all.some((a) => a.health.findings.proven > 0);
  const problemOptions = PROBLEMS.filter((p) => proven || p !== "yurist").map((p) => ({ value: p, label: tl(p) }));
  const pageHref = (p: number) => hrefWith("/pokritie", query, { str: p });
  const labels = (paged: { page: number; pages: number; from: number; to: number; total: number }) => ({
    nav: tl("pages"),
    prev: tl("prev"),
    next: tl("next"),
    page: tl("page", { page: paged.page, pages: paged.pages }),
    range: tl("range", { from: paged.from, to: paged.to, total: paged.total }),
  });

  const dv = (i?: { year: number; number: number }) => (i ? t("dvIssue", { number: i.number, year: i.year }) : "—");
  const n = (v?: number) => (v === undefined ? "—" : v.toLocaleString("bg-BG"));
  const tot = index.totals;
  const head = indexHeadline(index);
  const auto = index.totalsAutomatic;
  const autoHead = auto ? totalsHeadline(auto) : undefined;
  const held = heldBackRows(index.heldBack);
  const never = notBuilt(index.heldBack);
  const covered = new Set(all.map((a) => a.short));
  const queue = FINE_QUEUE.filter((q) => !covered.has(q.short));

  let body: ReactNode;
  if (view === "izvor") {
    const paged = paginate(matched, page);
    const rows = paged.rows.map((a) => coveredRow(a, getConsolidation(a.slug)));
    body = (
      <>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] border-collapse text-left text-[13.5px]">
            <thead className="sticky top-0 bg-background">
              <tr className="border-b border-border">
                {(["act", "source", "complete", "steps", "findings"] as const).map((h) => (
                  <th key={h} scope="col" className={`vx-eyebrow py-2 pr-4 font-normal ${h === "steps" || h === "findings" ? "text-right" : ""}`}>
                    {t(`col.${h}`)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.slug} className="border-b border-border-faint align-top">
                  <td className="py-2.5 pr-4">
                    <Link href={`/akt/${r.slug}`} className="mc-link font-medium">{r.short}</Link>
                    <span className="block text-[12.5px] text-text-secondary">{r.title}</span>
                    {r.annexesNotModelled ? <span className="mt-1 block text-[12px] text-text-tertiary">{t("annexesNotModelled")}</span> : null}
                  </td>
                  <td className="py-2.5 pr-4">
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
                  <td className="py-2.5 pr-4 font-mono text-[12.5px] tabular">{r.completeThrough ? formatDate(r.completeThrough, lang) : "—"}</td>
                  <td className="py-2.5 pr-4 text-right font-mono text-[12.5px] tabular">{r.steps.toLocaleString("bg-BG")}</td>
                  <td className="py-2.5 pr-4 text-right font-mono text-[12.5px] tabular">
                    {r.findings > 0 ? <Link href={`/akt/${r.slug}#findings`} className="mc-link">{r.findings}</Link> : <span className="text-text-tertiary">0</span>}
                  </td>
                </tr>
              ))}
              {rows.length === 0 ? (
                <tr>
                  <td colSpan={5} className="py-6 text-center text-text-secondary">{tl("empty")}</td>
                </tr>
              ) : null}
            </tbody>
            {matched.length > 1 ? (
              <tfoot>
                <tr className="border-t border-border font-mono text-[12.5px] tabular">
                  <th scope="row" colSpan={3} className="py-2.5 pr-4 text-left font-sans text-[13px] font-medium">{t("total", { count: matched.length })}</th>
                  <td className="py-2.5 pr-4 text-right">{matched.reduce((s, a) => s + stepsOf(a.slug), 0).toLocaleString("bg-BG")}</td>
                  <td className="py-2.5 pr-4 text-right">{matched.reduce((s, a) => s + a.health.findings.proven + a.health.findings.probable + a.health.findings.signal, 0)}</td>
                </tr>
              </tfoot>
            ) : null}
          </table>
        </div>
        <Pagination paged={paged} href={pageHref} labels={labels(paged)} />
        <p className="mt-3 max-w-3xl text-[12.5px] text-text-tertiary">{t("completeNote")}</p>
      </>
    );
  } else if (view === "znamenateli") {
    const paged = paginate(matched, page);
    const dens = paged.rows.map(denominatorRow);
    body = (
      <>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[880px] border-collapse text-left text-[13px]" data-denominators>
            <thead className="sticky top-0 bg-background">
              <tr className="border-b border-border">
                {DCOLS.map((h) => (
                  <th key={h} scope="col" className={`vx-eyebrow py-2 pr-3 font-normal ${h === "act" ? "" : "text-right"}`}>{t(`dcol.${h}`)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {dens.map((d) => (
                <tr key={d.slug} className="border-b border-border-faint font-mono tabular">
                  <td className="py-2 pr-3 font-sans"><Link href={`/akt/${d.slug}`} className="mc-link">{d.short}</Link></td>
                  <td className="py-2 pr-3 text-right">{n(d.extracted)}</td>
                  <td className="py-2 pr-3 text-right">{n(d.inScope)}</td>
                  <td className="py-2 pr-3 text-right">{n(d.checked)}</td>
                  <td className="py-2 pr-3 text-right">{n(d.outside)}</td>
                  <td className="py-2 pr-3 text-right">{n(d.wholeAct)}</td>
                  <td className="py-2 pr-3 text-right">{d.steps === undefined ? "—" : t("failedOf", { failed: n(d.failedSteps), steps: n(d.steps) })}</td>
                  <td className="py-2 pr-3 text-right">{d.defects}</td>
                  <td className="py-2 pr-3 text-right">{d.signals}</td>
                  <td className="py-2 pr-3 text-right">{d.deliberate ? <Link href={hrefWith("/pokritie", { q: d.short }, { izgled: "umishleni" })} className="mc-link">{d.deliberate}</Link> : 0}</td>
                </tr>
              ))}
              {dens.length === 0 ? (
                <tr>
                  <td colSpan={DCOLS.length} className="py-6 text-center font-sans text-text-secondary">{tl("empty")}</td>
                </tr>
              ) : null}
            </tbody>
            {/* The corpus totals, whatever the filters: curated acts, then automatic acts apart. */}
            <tfoot>
              <tr className="border-t border-border font-mono tabular">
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
        <Pagination paged={paged} href={pageHref} labels={labels(paged)} />
        <p className="mt-3 max-w-3xl text-[12.5px] text-text-tertiary">{t("denominatorsText")}</p>
      </>
    );
  } else {
    const deliberate = allDeliberate(getActsLight()).filter((d) => matchedSlugs.has(d.act));
    const paged = paginate(deliberate, page);
    body = (
      <>
        {paged.rows.length ? (
          <ol className="max-w-4xl divide-y divide-border-faint border-y border-border" data-deliberate={deliberate.length}>
            {paged.rows.map((d) => (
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
          <p className="text-[13px] text-text-tertiary">{isFiltered(actFilterQuery(filter)) ? tl("empty") : t("deliberateNone")}</p>
        )}
        <Pagination paged={paged} href={pageHref} labels={labels(paged)} />
        <p className="mt-3 max-w-3xl text-[12.5px] text-text-tertiary">{t("deliberateText")}</p>
      </>
    );
  }

  return (
    <Container className="py-8">
      <HashToQuery
        rules={[
          { hash: "denominators", param: "izgled", value: "znamenateli" },
          { hash: "deliberate", param: "izgled", value: "umishleni" },
        ]}
        path={path}
      />
      <SectionTabs current="/pokritie" label={tl("sections")} names={{ acts: tn("acts"), committees: tn("committees"), coverage: tn("coverage") }} />
      <ListTitle
        count={matched.length === all.length ? all.length : `${matched.length} / ${all.length}`}
        after={<span className="font-mono text-[12px] tabular text-text-tertiary">{formatDate(index.asOf, lang)}</span>}
      >
        {t("title")}
      </ListTitle>

      <nav aria-label={t("title")} className="mt-4 inline-flex rounded-md border border-border p-0.5 text-[13px]">
        {VIEWS.map((v) => (
          <Link
            key={v}
            href={hrefWith("/pokritie", actFilterQuery(filter), v === "izvor" ? {} : { izgled: v })}
            aria-current={v === view ? "page" : undefined}
            scroll={false}
            className={`rounded-[5px] px-3 py-1.5 ${v === view ? "bg-surface-muted text-text-primary" : "text-text-secondary hover:text-text-primary"}`}
          >
            {t(`view.${v}`)}
          </Link>
        ))}
      </nav>

      <FilterForm key={JSON.stringify(query)} action={path} label={tl("filters")} className="mt-3">
        <FilterText name="q" label={tl("name")} value={filter.q} placeholder={tl("namePlaceholder")} />
        <FilterSelect name="vid" label={tl("vid")} value={filter.vid} all={tl("all")} options={[{ value: "kurirani", label: tl("kurirani") }, { value: "avtomatichni", label: tl("avtomatichni") }]} />
        <FilterSelect name="problemi" label={tl("problemi")} value={filter.problemi} all={tl("all")} options={problemOptions} />
        <FilterSelect name="komisia" label={tl("komisia")} value={filter.komisia} all={tl("all")} options={committeeOptions(all.map((a) => a.slug)).map((c) => ({ value: c.id, label: c.name }))} />
        <FilterSelect name="godina" label={tl("godina")} value={filter.godina} all={tl("all")} options={promulgationYears(all).map((y) => ({ value: y, label: String(y) }))} />
        {view === "izvor" ? null : <input type="hidden" name="izgled" value={view} />}
        <button type="submit" className="h-9 rounded-md border border-border px-3 text-[13px] hover:bg-surface-muted">{tl("apply")}</button>
        {isFiltered(actFilterQuery(filter)) ? <Link href={hrefWith("/pokritie", viewQ, {})} className="mc-link ml-1 text-[13px] text-text-secondary">{tl("clear")}</Link> : null}
      </FilterForm>

      <div className="mt-5">{body}</div>

      {held.length || never.beforeHtml || never.noBase ? (
        <>
          <h2 id="held-back" className="mt-14 scroll-mt-20 text-[17px] font-medium tracking-tight">{t("heldBack")}</h2>
          <div className="mt-3 overflow-x-auto">
            <table className="w-full max-w-4xl border-collapse text-left text-[13.5px]" data-held-back={held.length}>
              <thead>
                <tr className="border-b border-border">
                  <th scope="col" className="vx-eyebrow py-2 pr-4 font-normal">{t("col.act")}</th>
                  <th scope="col" className="vx-eyebrow py-2 pr-4 font-normal">{t("heldReason")}</th>
                </tr>
              </thead>
              <tbody>
                {held.map((h) => (
                  <tr key={h.short + h.title} className="border-b border-border-faint align-top">
                    <td className="py-2.5 pr-4">
                      <span className="font-medium">{h.short}</span>
                      <span className="block text-[12.5px] text-text-secondary">{h.title}</span>
                    </td>
                    <td className="py-2.5 pr-4">{h.reason[lang]}</td>
                  </tr>
                ))}
                {never.beforeHtml ? (
                  <tr className="border-b border-border-faint">
                    <td className="py-2.5 pr-4 font-medium">{t("lawsCount", { count: never.beforeHtml })}</td>
                    <td className="py-2.5 pr-4">{t("beforeHtml")}</td>
                  </tr>
                ) : null}
                {never.noBase ? (
                  <tr className="border-b border-border-faint">
                    <td className="py-2.5 pr-4 font-medium">{t("lawsCount", { count: never.noBase })}</td>
                    <td className="py-2.5 pr-4">{t("noBase")}</td>
                  </tr>
                ) : null}
              </tbody>
            </table>
          </div>
        </>
      ) : null}

      <h2 className="mt-14 text-[17px] font-medium tracking-tight">{t("outside")}</h2>
      <p className="mt-2 max-w-2xl text-[14px] text-text-secondary">{t("outsideText")}</p>

      <h2 className="mt-14 text-[17px] font-medium tracking-tight">{t("next")}</h2>
      <p className="mt-2 max-w-2xl text-[14px] text-text-secondary">{t("nextText")}</p>
      <ol className="mt-4 max-w-3xl divide-y divide-border-faint border-y border-border text-[13.5px]">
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

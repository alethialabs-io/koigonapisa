// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import type { ReactNode } from "react";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { FilterForm } from "@/components/filter-form";
import { HashToQuery } from "@/components/hash-to-query";
import { EmptyState, FilterChips, FilterMulti, FilterText, FilterYears, ListTitle, Pagination } from "@/components/list-ui";
import { Container } from "@/components/marks";
import { Link } from "@/i18n/navigation";
import { DELIBERATE_RULE, allDeliberate, indexHeadline, totalsHeadline } from "@/lib/buckets";
import { DCOLS, coveredRow, denominatorRow, FINE_QUEUE, heldBackRows, notBuilt } from "@/lib/coverage";
import { getActsLight, getConsolidation, getIndex } from "@/lib/data";
import { formatDate, localePath } from "@/lib/format";
import { actFacts } from "@/lib/act-facets";
import { actFilterUi } from "@/lib/act-filter-ui";
import { actFilterQuery, filterActsBy, hrefWith, isFiltered, one, pageParam, paginate, parseActFilter, promulgationYears, type RawQuery } from "@/lib/list-query";
import { pageMeta } from "@/lib/meta";
import type { Lang } from "@/lib/trust";

type Params = Promise<{ locale: string }>;

const VIEWS = ["izvor", "znamenateli", "umishleni"] as const;
type View = (typeof VIEWS)[number];

/** Applied steps per act (the store's catalog keeps the count). */
const stepsOf = (slug: string) => getConsolidation(slug)?.steps ?? 0;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "coverage" });
  return pageMeta({ title: t("title"), description: t("lede"), path: "/pokritie" });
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
  const index = getIndex();
  const all = index.acts;

  const izgled = one(raw.izgled);
  const view: View = (VIEWS as readonly string[]).includes(izgled) ? (izgled as View) : "izvor";
  const filter = parseActFilter(raw);
  const viewQ = view === "izvor" ? {} : { izgled: view };
  const query = { ...actFilterQuery(filter), ...viewQ };
  const facts = actFacts();
  const matched = filterActsBy(all, filter, facts).sort((x, y) => x.short.localeCompare(y.short, "bg"));
  const matchedSlugs = new Set(matched.map((a) => a.slug));
  const page = pageParam(raw);
  const path = localePath(lang, "/pokritie");
  const ui = await actFilterUi(all, filter, facts, "/pokritie", query);
  const clearHref = hrefWith("/pokritie", viewQ, {});
  const mixed = matched.some((a) => a.curation === "automatic") && matched.some((a) => a.curation !== "automatic");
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
          <table className="ui-table min-w-[720px]">
            <thead>
              <tr>
                {(["act", "source", "complete", "steps", "findings"] as const).map((h) => (
                  <th key={h} scope="col" className={h === "steps" || h === "findings" ? "!text-right" : ""}>
                    {t(`col.${h}`)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.slug} className="align-top">
                  <td>
                    <Link href={`/akt/${r.slug}`} className="mc-link font-medium">{r.short}</Link>
                    <span className="block text-[12.5px] text-text-secondary">{r.title}</span>
                    {r.annexesNotModelled ? <span className="mt-1 block text-[12px] text-text-tertiary">{t("annexesNotModelled")}</span> : null}
                  </td>
                  <td>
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
                  <td className="font-mono text-[12.5px] tabular">{r.completeThrough ? formatDate(r.completeThrough, lang) : "—"}</td>
                  <td className="num text-[12.5px]">{r.steps.toLocaleString("bg-BG")}</td>
                  <td className="num text-[12.5px]">
                    {r.findings > 0 ? <Link href={`/akt/${r.slug}#findings`} className="mc-link">{r.findings}</Link> : <span className="text-text-tertiary">0</span>}
                  </td>
                </tr>
              ))}
              {rows.length === 0 ? <EmptyState colSpan={5} clearHref={clearHref} /> : null}
            </tbody>
            {matched.length > 1 ? (
              <tfoot>
                <tr className="border-t border-border text-text-secondary">
                  <th scope="row" colSpan={3} className="t-label !text-left">{t(mixed ? "totalMixed" : "total", { count: matched.length })}</th>
                  <td className="num text-[12.5px]">{matched.reduce((s, a) => s + stepsOf(a.slug), 0).toLocaleString("bg-BG")}</td>
                  <td className="num text-[12.5px]">{matched.reduce((s, a) => s + a.health.findings.proven + a.health.findings.probable + a.health.findings.signal, 0)}</td>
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
          <table className="ui-table min-w-[880px] !text-[13px]" data-denominators>
            <thead>
              <tr>
                {DCOLS.map((h) => (
                  <th key={h} scope="col" className={h === "act" ? "" : "!text-right"}>{t(`dcol.${h}`)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {dens.map((d) => (
                <tr key={d.slug} className="font-mono tabular">
                  <td className="font-sans"><Link href={`/akt/${d.slug}`} className="mc-link">{d.short}</Link></td>
                  <td className="num">{n(d.extracted)}</td>
                  <td className="num">{n(d.inScope)}</td>
                  <td className="num">{n(d.checked)}</td>
                  <td className="num">{n(d.outside)}</td>
                  <td className="num">{n(d.wholeAct)}</td>
                  <td className="num">{d.steps === undefined ? "—" : t("failedOf", { failed: n(d.failedSteps), steps: n(d.steps) })}</td>
                  <td className="num">{d.defects}</td>
                  <td className="num">{d.signals}</td>
                  <td className="num">{d.deliberate ? <Link href={hrefWith("/pokritie", { q: d.short }, { izgled: "umishleni" })} className="mc-link">{d.deliberate}</Link> : 0}</td>
                </tr>
              ))}
              {dens.length === 0 ? <EmptyState colSpan={DCOLS.length} clearHref={clearHref} /> : null}
            </tbody>
            {/* The corpus totals, whatever the filters: curated acts, then automatic acts apart. */}
            <tfoot>
              <tr className="border-t border-border font-mono tabular">
                <th scope="row" className="!text-left font-sans t-label font-medium">{t(auto ? "totalCurated" : "total", { count: tot.acts })}</th>
                <td className="num">{n(tot.extracted)}</td>
                <td className="num">{n(tot.inScope)}</td>
                <td className="num">{n(tot.checked)}</td>
                <td className="num">{n(tot.outside)}</td>
                <td className="num">{n(tot.wholeAct)}</td>
                <td className="num">{tot.steps === undefined ? "—" : t("failedOf", { failed: n(tot.failedSteps), steps: n(tot.steps) })}</td>
                <td className="num">{head.defects}</td>
                <td className="num">{head.signals}</td>
                <td className="num">{head.deliberate}</td>
              </tr>
              {auto && autoHead ? (
                <tr className="font-mono tabular">
                  <th scope="row" className="!text-left font-sans t-label font-medium">{t("totalAutomatic", { count: auto.acts })}</th>
                  <td className="num">{n(auto.extracted)}</td>
                  <td className="num">{n(auto.inScope)}</td>
                  <td className="num">{n(auto.checked)}</td>
                  <td className="num">{n(auto.outside)}</td>
                  <td className="num">{n(auto.wholeAct)}</td>
                  <td className="num">{auto.steps === undefined ? "—" : t("failedOf", { failed: n(auto.failedSteps), steps: n(auto.steps) })}</td>
                  <td className="num">{autoHead.defects}</td>
                  <td className="num">{autoHead.signals}</td>
                  <td className="num">{autoHead.deliberate}</td>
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
          isFiltered(actFilterQuery(filter)) ? <EmptyState clearHref={clearHref} /> : <p className="t-label text-text-tertiary">{t("deliberateNone")}</p>
        )}
        <Pagination paged={paged} href={pageHref} labels={labels(paged)} />
        <p className="mt-3 max-w-3xl text-[12.5px] text-text-tertiary">{t("deliberateText")}</p>
      </>
    );
  }

  return (
    <Container className="pt-4 pb-16 md:pt-6">
      <HashToQuery
        rules={[
          { hash: "denominators", param: "izgled", value: "znamenateli" },
          { hash: "deliberate", param: "izgled", value: "umishleni" },
        ]}
        path={path}
      />
      <ListTitle
        count={matched.length === all.length ? all.length : `${matched.length} / ${all.length}`}
        after={<span className="font-mono text-[12px] tabular text-text-tertiary">{formatDate(index.asOf, lang)}</span>}
      >
        {t("title")}
      </ListTitle>

      <nav aria-label={t("views")} className="ui-tabs mt-2">
        {VIEWS.map((v) => (
          <Link key={v} href={hrefWith("/pokritie", actFilterQuery(filter), v === "izvor" ? {} : { izgled: v })} aria-current={v === view ? "page" : undefined} scroll={false}>
            {t(`view.${v}`)}
          </Link>
        ))}
      </nav>

      <FilterForm
        key={JSON.stringify(query)}
        action={path}
        label={tl("filters")}
        className="mt-3"
        lead={<FilterText name="q" label={tl("name")} value={filter.q} placeholder={tl("namePlaceholder")} />}
        toggle={{ label: tl("filters"), count: ui.chips.filter((c) => c.key !== "q").length }}
      >
        {ui.facets.map((x) => (
          <FilterMulti key={x.name} name={x.name} label={x.label} options={x.options} selected={x.selected} />
        ))}
        <FilterYears label={tl("godina")} years={promulgationYears(all)} ot={filter.ot} to={filter.do} />
        {view === "izvor" ? null : <input type="hidden" name="izgled" value={view} />}
        <noscript>
          <button type="submit" className="ui-btn ui-btn--primary">{tl("apply")}</button>
        </noscript>
      </FilterForm>
      <FilterChips chips={ui.chips} clearHref={clearHref} count={tl("actsCount", { count: matched.length })} />

      <div className="mt-3">{body}</div>

      {held.length || never.beforeHtml || never.noBase ? (
        <>
          <h2 id="held-back" className="t-heading mt-12 scroll-mt-20">{t("heldBack")}</h2>
          <div className="mt-3 overflow-x-auto">
            <table className="ui-table max-w-4xl" data-held-back={held.length}>
              <thead>
                <tr>
                  <th scope="col">{t("col.act")}</th>
                  <th scope="col">{t("heldReason")}</th>
                </tr>
              </thead>
              <tbody>
                {held.map((h) => (
                  <tr key={h.short + h.title} className="align-top">
                    <td>
                      <span className="font-medium">{h.short}</span>
                      <span className="block text-[12.5px] text-text-secondary">{h.title}</span>
                    </td>
                    <td>{h.reason[lang]}</td>
                  </tr>
                ))}
                {never.beforeHtml ? (
                  <tr>
                    <td className="font-medium">{t("lawsCount", { count: never.beforeHtml })}</td>
                    <td>{t("beforeHtml")}</td>
                  </tr>
                ) : null}
                {never.noBase ? (
                  <tr>
                    <td className="font-medium">{t("lawsCount", { count: never.noBase })}</td>
                    <td>{t("noBase")}</td>
                  </tr>
                ) : null}
              </tbody>
            </table>
          </div>
        </>
      ) : null}

      <h2 className="t-heading mt-12">{t("outside")}</h2>
      <p className="mt-2 max-w-2xl text-[14px] text-text-secondary">{t("outsideText")}</p>

      <h2 className="t-heading mt-12">{t("next")}</h2>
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

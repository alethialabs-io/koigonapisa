// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { CopyButton } from "@/components/copy-button";
import { FilterForm } from "@/components/filter-form";
import { HashToQuery } from "@/components/hash-to-query";
import { EmptyState, FilterChips, FilterMulti, FilterYears, ListTitle, Pagination, type Chip } from "@/components/list-ui";
import { Container, TierMark } from "@/components/marks";
import { Link } from "@/i18n/navigation";
import { COMMITTEES } from "@/lib/committees";
import { committeeLists, committeeMarkdown, committeeRows, filterCommitteeRows, type CommitteeFacet, type CommitteeRow, type CommitteeRowFilter } from "@/lib/committee-list";
import { getActsLight, getIndex } from "@/lib/data";
import { formatDate, formatDv, localePath } from "@/lib/format";
import { DEFECT_KINDS, hrefWith, hrefWithout, isFiltered, many, pageParam, paginate, yearRange, type Query, type RawQuery } from "@/lib/list-query";
import { pageMeta } from "@/lib/meta";
import type { Lang } from "@/lib/trust";

type Params = Promise<{ locale: string }>;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "committees" });
  return pageMeta({ title: t("title"), description: t("lede"), path: "/komisii" });
}

const TIER_PARAM = { yurist: "proven", veroyatno: "probable" } as const;
type TierParam = keyof typeof TIER_PARAM;

/**
 * „Комисии“ (#70, #146, the redo): every problem in the acts each committee of the National
 * Assembly leads, oldest first, as one table filtered by committee, act, tier, kind and years.
 * Unfiltered, the committees and their figures lead; with one committee chosen, its list can be
 * copied as Markdown or fetched as a digest.
 */
export default async function CommitteesPage({ params, searchParams }: { params: Params; searchParams: Promise<RawQuery> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const lang = locale as Lang;
  const raw = await searchParams;
  const t = await getTranslations("committees");
  const tt = await getTranslations("tier");
  const tk = await getTranslations("kind");
  const tl = await getTranslations("list");
  const tn = await getTranslations("nav");
  const { asOf } = getIndex();
  const lists = committeeLists(getActsLight());
  const all = committeeRows(lists);

  const komisia = many(raw.komisia, lists.map((l) => l.id));
  const actsAll = lists.flatMap((l) => l.acts).filter((a) => a.breaks.length);
  const akt = many(raw.akt, (s) => actsAll.some((a) => a.slug === s));
  const tierParams = many(raw.problemi, Object.keys(TIER_PARAM) as TierParam[]);
  const defekt = many(raw.defekt, DEFECT_KINDS);
  const years = yearRange(raw);
  const filter: CommitteeRowFilter = { komisia, akt, tier: tierParams.map((p) => TIER_PARAM[p]), defekt, ...years };
  const query: Query = { komisia, akt, problemi: tierParams, defekt, ot: years.ot, do: years.do };
  const matched = filterCommitteeRows(all, filter);
  const paged = paginate(matched, pageParam(raw));
  const path = localePath(lang, "/komisii");
  const chosen = komisia.length === 1 ? lists.find((l) => l.id === komisia[0]) : undefined;
  const filtered = isFiltered(query);

  const counts = <T extends string>(facet: CommitteeFacet, values: readonly T[], key: (r: CommitteeRow) => string) => {
    const base = filterCommitteeRows(all, filter, facet);
    const n = new Map<string, number>();
    for (const r of base) n.set(key(r), (n.get(key(r)) ?? 0) + 1);
    return (v: T) => n.get(v) ?? 0;
  };
  const cK = counts("komisia", lists.map((l) => l.id), (r) => r.committee);
  const cA = counts("akt", actsAll.map((a) => a.slug), (r) => r.act);
  const cT = counts("tier", ["proven", "probable"], (r) => r.finding.tier);
  const cD = counts("defekt", DEFECT_KINDS, (r) => r.finding.kind);
  const tiersPresent = (Object.keys(TIER_PARAM) as TierParam[]).filter((p) => all.some((r) => r.finding.tier === TIER_PARAM[p]));
  const kindsPresent = DEFECT_KINDS.filter((k) => all.some((r) => r.finding.kind === k));
  const actChoices = (komisia.length ? lists.filter((l) => komisia.includes(l.id)).flatMap((l) => l.acts) : actsAll)
    .filter((a) => a.breaks.length)
    .sort((x, y) => x.short.localeCompare(y.short, "bg"));

  const facets = [
    { name: "komisia", label: tl("komisia"), selected: komisia, options: lists.map((l) => ({ value: l.id, label: l.name, count: cK(l.id) })) },
    { name: "akt", label: tl("akt"), selected: akt, options: actChoices.map((a) => ({ value: a.slug, label: a.short, count: cA(a.slug) })) },
    { name: "problemi", label: tl("tier"), selected: tierParams, options: tiersPresent.map((p) => ({ value: p, label: tt(TIER_PARAM[p]), count: cT(TIER_PARAM[p]) })) },
    { name: "defekt", label: tl("defekt"), selected: defekt, options: kindsPresent.map((k) => ({ value: k, label: tk(k), count: cD(k) })) },
  ].filter((x) => x.options.length > 1 || x.selected.length);

  const chips: Chip[] = facets.flatMap((x) =>
    x.selected.map((v) => ({ key: `${x.name}=${v}`, facet: x.label, label: x.options.find((o) => o.value === v)?.label ?? v, href: hrefWithout("/komisii", query, x.name, v) })),
  );
  if (years.ot !== undefined || years.do !== undefined)
    chips.push({ key: "years", facet: tl("godinaBroken"), label: years.ot === years.do ? String(years.ot) : `${years.ot ?? "…"}–${years.do ?? "…"}`, href: hrefWith("/komisii", query, { ot: undefined, do: undefined }) });
  const brokenYears = [...new Set(all.map((r) => r.finding.brokenSince?.date.slice(0, 4)).filter((y): y is string => Boolean(y)))].map(Number).sort((a, b) => b - a);

  return (
    <Container className="pt-4 pb-16 md:pt-6">
      <HashToQuery rules={[{ hash: "k-", param: "komisia" }]} path={path} />
      <ListTitle count={matched.length === all.length ? all.length : `${matched.length} / ${all.length}`}>{chosen ? chosen.name : t("title")}</ListTitle>

      <FilterForm key={JSON.stringify(query)} action={path} label={tl("filters")} className="mt-3" toggle={{ label: tl("filters"), count: chips.length }}>
        {facets.map((x) => (
          <FilterMulti key={x.name} name={x.name} label={x.label} options={x.options} selected={x.selected} />
        ))}
        <FilterYears label={tl("godinaBroken")} years={brokenYears} ot={years.ot} to={years.do} />
        <noscript>
          <button type="submit" className="ui-btn ui-btn--primary">{tl("apply")}</button>
        </noscript>
      </FilterForm>
      <FilterChips chips={chips} clearHref="/komisii" count={tl("problemsCount", { count: matched.length })} />

      {chosen ? (
        <div className="mt-3 flex flex-wrap items-center gap-2 t-label text-text-secondary">
          <span className="mr-2">{t("summary", { breaks: chosen.total, acts: chosen.acts.length })}</span>
          {chosen.current ? null : <span className="ui-badge mr-2">{t("past", { assembly: COMMITTEES.committees[chosen.id]!.assembly })}</span>}
          <CopyButton text={committeeMarkdown(chosen, lang, asOf, (k) => tk(k))} label={t("copy")} done={t("copied")} failed={t("copyFailed")} />
          <a href={`/api/v1/digest?committee=${chosen.id}&lang=${lang}`} className="ui-btn">{t("digest")}</a>
          <a href={chosen.url} className="ui-btn ui-btn--ghost" rel="noopener">parliament.bg</a>
        </div>
      ) : !filtered ? (
        <div className="mt-4 overflow-x-auto">
          <table className="ui-table max-w-3xl" data-committees={lists.length}>
            <thead>
              <tr>
                <th scope="col">{tl("komisia")}</th>
                <th scope="col" className="!text-right">{tn("acts")}</th>
                <th scope="col" className="!text-right">{tt("probable")}</th>
                <th scope="col" className="!text-right">{tt("signal")}</th>
              </tr>
            </thead>
            <tbody>
              {lists.map((l) => (
                <tr key={l.id}>
                  <td><Link href={`/komisii?komisia=${l.id}`} className="hover:underline">{l.name}</Link></td>
                  <td className="num">{l.acts.length}</td>
                  <td className={`num ${l.total ? "" : "zero"}`}>{l.total}</td>
                  <td className="num text-text-secondary">{l.acts.reduce((n, a) => n + a.signals, 0)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}

      {!chosen && !filtered ? <h2 className="mt-10 t-heading">{t("problems")}</h2> : null}
      <div className="mt-4 overflow-x-auto">
        <table className="ui-table min-w-[760px]">
          <thead>
            <tr>
              {(["reference", "kind", "tier", "since", "dv", ...(chosen ? [] : ["committee"])] as const).map((c) => (
                <th key={c} scope="col">{t(`col.${c}`)}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {paged.rows.map((r) => (
              <tr key={r.finding.id} className="align-baseline">
                <td>
                  <Link href={`/nahodka/${r.finding.id}`} className="hover:underline">{r.finding.src.label} → {r.finding.tgt.label}</Link>
                </td>
                <td className="t-label text-text-secondary">{tk(r.finding.kind)}</td>
                <td className="whitespace-nowrap"><TierMark tier={r.finding.tier} label={tt(r.finding.tier)} /></td>
                <td className="whitespace-nowrap font-mono text-[12px] tabular text-text-secondary">{r.finding.brokenSince ? formatDate(r.finding.brokenSince.date, lang) : "–"}</td>
                <td className="whitespace-nowrap font-mono text-[12px] tabular text-text-secondary" title={r.finding.brokenSince?.cause?.dv ? formatDv(r.finding.brokenSince.cause.dv, lang) : undefined}>
                  {r.finding.brokenSince?.cause?.dv ? `бр. ${r.finding.brokenSince.cause.dv.number}/${r.finding.brokenSince.cause.dv.year}` : "–"}
                </td>
                {chosen ? null : (
                  <td className="t-label text-text-secondary">
                    <Link href={hrefWith("/komisii", query, { komisia: [r.committee], akt: undefined })} className="hover:underline">{r.committeeName}</Link>
                  </td>
                )}
              </tr>
            ))}
            {paged.rows.length === 0 ? <EmptyState colSpan={6} clearHref="/komisii" /> : null}
          </tbody>
        </table>
      </div>
      <Pagination
        paged={paged}
        href={(p) => hrefWith("/komisii", query, { str: p })}
        labels={{
          nav: tl("pages"),
          prev: tl("prev"),
          next: tl("next"),
          page: tl("page", { page: paged.page, pages: paged.pages }),
          range: tl("range", { from: paged.from, to: paged.to, total: paged.total }),
        }}
      />
      <p className="mt-10 max-w-2xl t-meta text-text-tertiary">
        {t("basis", { assembly: COMMITTEES.assembly, date: formatDate(asOf, lang) })} {t("footer")}
      </p>
    </Container>
  );
}

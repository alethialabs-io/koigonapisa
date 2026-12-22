// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { FilterForm } from "@/components/filter-form";
import { Leaderboard } from "@/components/leaderboard";
import { FilterChips, FilterMulti, FilterText, FilterYears, ListTitle, Pagination } from "@/components/list-ui";
import { Container } from "@/components/marks";
import { Link } from "@/i18n/navigation";
import { actFacts } from "@/lib/act-facets";
import { actFilterUi } from "@/lib/act-filter-ui";
import { getIndex } from "@/lib/data";
import { localePath } from "@/lib/format";
import { actColumns, sortActs, type ActCol } from "@/lib/leaderboard";
import { actFilterQuery, filterActsBy, hrefWith, one, pageParam, paginate, parseActFilter, promulgationYears, type RawQuery } from "@/lib/list-query";
import { pageMeta } from "@/lib/meta";
import type { Lang } from "@/lib/trust";

type Params = Promise<{ locale: string }>;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "acts" });
  return pageMeta({ title: t("title"), description: t("description", { count: getIndex().totals.acts }), path: "/aktove" });
}

/** Every act, filtered, sorted and paged by the query (docs/DESIGN.md „List page“). */
export default async function ActsPage({ params, searchParams }: { params: Params; searchParams: Promise<RawQuery> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const lang = locale as Lang;
  const raw = await searchParams;
  const t = await getTranslations("acts");
  const tl = await getTranslations("list");
  const all = getIndex().acts;
  const cols = actColumns(all);
  const facts = actFacts();

  const filter = parseActFilter(raw);
  const podredba = one(raw.podredba) as ActCol;
  const col: ActCol = cols.includes(podredba) ? podredba : "probable";
  const red = one(raw.red);
  const dir: 1 | -1 = red === "asc" ? 1 : red === "desc" ? -1 : col === "act" ? 1 : -1;
  const sortQ = col === "probable" && dir === -1 ? {} : { podredba: col, red: dir === 1 ? "asc" : "desc" };
  const query = { ...actFilterQuery(filter), ...sortQ };

  const matched = sortActs(filterActsBy(all, filter, facts), col, dir);
  const paged = paginate(matched, pageParam(raw));
  const path = localePath(lang, "/aktove");
  const ui = await actFilterUi(all, filter, facts, "/aktove", query);
  const clearHref = hrefWith("/aktove", sortQ, {});

  return (
    <Container className="pt-4 pb-16 md:pt-6">
      <ListTitle count={matched.length === all.length ? all.length : `${matched.length} / ${all.length}`}>{t("title")}</ListTitle>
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
        {"podredba" in sortQ ? (
          <>
            <input type="hidden" name="podredba" value={sortQ.podredba} />
            <input type="hidden" name="red" value={sortQ.red} />
          </>
        ) : null}
        <noscript>
          <button type="submit" className="ui-btn ui-btn--primary">{tl("apply")}</button>
        </noscript>
      </FilterForm>
      <FilterChips chips={ui.chips} clearHref={clearHref} count={tl("actsCount", { count: matched.length })} />
      {filter.q ? (
        <p className="mt-2 t-label">
          <Link href={`/tarsene?${new URLSearchParams({ q: filter.q })}`} className="mc-link text-text-secondary">{tl("searchText", { q: filter.q })}</Link>
        </p>
      ) : null}
      <div className="mt-3">
        <Leaderboard
          rows={paged.rows}
          matched={matched}
          cols={cols}
          sort={{ col, dir }}
          sortHref={(c, d) => hrefWith("/aktove", actFilterQuery(filter), c === "probable" && d === -1 ? {} : { podredba: c, red: d === 1 ? "asc" : "desc" })}
          clearHref={ui.chips.length ? clearHref : undefined}
          lang={lang}
        />
      </div>
      <Pagination
        paged={paged}
        href={(p) => hrefWith("/aktove", query, { str: p })}
        labels={{
          nav: tl("pages"),
          prev: tl("prev"),
          next: tl("next"),
          page: tl("page", { page: paged.page, pages: paged.pages }),
          range: tl("range", { from: paged.from, to: paged.to, total: paged.total }),
        }}
      />
    </Container>
  );
}

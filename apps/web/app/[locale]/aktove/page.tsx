// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { FilterForm } from "@/components/filter-form";
import { Leaderboard } from "@/components/leaderboard";
import { FilterSelect, FilterText, ListTitle, Pagination, SectionTabs } from "@/components/list-ui";
import { Container } from "@/components/marks";
import { Link } from "@/i18n/navigation";
import { getIndex } from "@/lib/data";
import { localePath } from "@/lib/format";
import { actColumns, sortActs, type ActCol } from "@/lib/leaderboard";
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
import { withSocial } from "@/lib/meta";

type Params = Promise<{ locale: string }>;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "acts" });
  return withSocial({ title: t("title"), description: t("lede"), alternates: { canonical: localePath(locale as Lang, "/aktove") } });
}

/** Every act, filtered, sorted and paged by the query (docs/DESIGN.md). */
export default async function ActsPage({ params, searchParams }: { params: Params; searchParams: Promise<RawQuery> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const lang = locale as Lang;
  const raw = await searchParams;
  const t = await getTranslations("acts");
  const tl = await getTranslations("list");
  const tn = await getTranslations("nav");
  const all = getIndex().acts;
  const cols = actColumns(all);

  const filter = parseActFilter(raw);
  const podredba = one(raw.podredba) as ActCol;
  const col: ActCol = cols.includes(podredba) ? podredba : "probable";
  const red = one(raw.red);
  const dir: 1 | -1 = red === "asc" ? 1 : red === "desc" ? -1 : col === "act" ? 1 : -1;
  const sortQ = col === "probable" && dir === -1 ? {} : { podredba: col, red: dir === 1 ? "asc" : "desc" };
  const query = { ...actFilterQuery(filter), ...sortQ };

  const matched = sortActs(filterActsBy(all, filter), col, dir);
  const paged = paginate(matched, pageParam(raw));
  const path = localePath(lang, "/aktove");
  const proven = all.some((a) => a.health.findings.proven > 0);
  const problemOptions = PROBLEMS.filter((p) => proven || p !== "yurist").map((p) => ({ value: p, label: tl(p) }));

  return (
    <Container className="py-8">
      <SectionTabs current="/aktove" label={tl("sections")} names={{ acts: tn("acts"), committees: tn("committees"), coverage: tn("coverage") }} />
      <ListTitle count={matched.length === all.length ? all.length : `${matched.length} / ${all.length}`}>{t("title")}</ListTitle>
      <FilterForm key={JSON.stringify(query)} action={path} label={tl("filters")} className="mt-4">
        <FilterText name="q" label={tl("name")} value={filter.q} placeholder={tl("namePlaceholder")} />
        <FilterSelect name="vid" label={tl("vid")} value={filter.vid} all={tl("all")} options={[{ value: "kurirani", label: tl("kurirani") }, { value: "avtomatichni", label: tl("avtomatichni") }]} />
        <FilterSelect name="problemi" label={tl("problemi")} value={filter.problemi} all={tl("all")} options={problemOptions} />
        <FilterSelect name="komisia" label={tl("komisia")} value={filter.komisia} all={tl("all")} options={committeeOptions(all.map((a) => a.slug)).map((c) => ({ value: c.id, label: c.name }))} />
        <FilterSelect name="godina" label={tl("godina")} value={filter.godina} all={tl("all")} options={promulgationYears(all).map((y) => ({ value: y, label: String(y) }))} />
        {"podredba" in sortQ ? (
          <>
            <input type="hidden" name="podredba" value={sortQ.podredba} />
            <input type="hidden" name="red" value={sortQ.red} />
          </>
        ) : null}
        <button type="submit" className="h-9 rounded-md border border-border px-3 text-[13px] hover:bg-surface-muted">{tl("apply")}</button>
        {isFiltered(actFilterQuery(filter)) ? (
          <Link href={hrefWith("/aktove", sortQ, {})} className="mc-link ml-1 text-[13px] text-text-secondary">{tl("clear")}</Link>
        ) : null}
      </FilterForm>
      {filter.q ? (
        <p className="mt-3 text-[13px]">
          <Link href={`/tarsene?${new URLSearchParams({ q: filter.q })}`} className="mc-link text-text-secondary">{tl("searchText", { q: filter.q })}</Link>
        </p>
      ) : null}
      <div className="mt-5">
        <Leaderboard
          rows={paged.rows}
          matched={matched}
          cols={cols}
          sort={{ col, dir }}
          sortHref={(c, d) => hrefWith("/aktove", actFilterQuery(filter), c === "probable" && d === -1 ? {} : { podredba: c, red: d === 1 ? "asc" : "desc" })}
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

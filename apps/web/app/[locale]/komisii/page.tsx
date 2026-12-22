// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { CopyButton } from "@/components/copy-button";
import { FilterForm } from "@/components/filter-form";
import { HashToQuery } from "@/components/hash-to-query";
import { FilterSelect, ListTitle, Pagination, SectionTabs } from "@/components/list-ui";
import { Container, TierMark } from "@/components/marks";
import { Link } from "@/i18n/navigation";
import { COMMITTEES } from "@/lib/committees";
import { committeeLists, committeeMarkdown, committeeRows, filterCommitteeRows, type CommitteeRowFilter } from "@/lib/committee-list";
import { getActsLight, getIndex } from "@/lib/data";
import { formatDate, formatDv, localePath } from "@/lib/format";
import { hrefWith, isFiltered, one, pageParam, paginate, yearParam, type RawQuery } from "@/lib/list-query";
import type { Lang } from "@/lib/trust";
import { withSocial } from "@/lib/meta";

type Params = Promise<{ locale: string }>;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "committees" });
  return withSocial({ title: t("title"), description: t("lede"), alternates: { canonical: localePath(locale as Lang, "/komisii") } });
}

/**
 * „По комисии“ (#70, #146): every problem in the acts each committee of the National Assembly
 * leads, oldest first, as one filtered, paged table. With a committee chosen, its list can be copied
 * as Markdown or fetched as a digest.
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

  const komisia = one(raw.komisia, 80);
  const chosen = lists.find((l) => l.id === komisia);
  const akt = one(raw.akt, 80);
  const actChoices = (chosen ? chosen.acts : lists.flatMap((l) => l.acts)).filter((a) => a.breaks.length).sort((x, y) => x.short.localeCompare(y.short, "bg"));
  const actOk = actChoices.some((a) => a.slug === akt);
  const tiers = [...new Set(all.map((r) => r.finding.tier))];
  const problemi = one(raw.problemi);
  const tier = problemi === "yurist" ? "proven" : problemi === "veroyatno" ? "probable" : undefined;
  const filter: CommitteeRowFilter = { komisia: chosen?.id, akt: actOk ? akt : undefined, tier: tier && tiers.includes(tier) ? tier : undefined, godina: yearParam(raw) };
  const query = { komisia: filter.komisia, akt: filter.akt, problemi: filter.tier ? problemi : undefined, godina: filter.godina };
  const matched = filterCommitteeRows(all, filter);
  const paged = paginate(matched, pageParam(raw));
  const years = [...new Set(all.map((r) => r.finding.brokenSince?.date.slice(0, 4)).filter((y): y is string => Boolean(y)))].sort().reverse();
  const path = localePath(lang, "/komisii");
  const cell = "px-3 py-2.5 first:pl-0 last:pr-0";

  return (
    <Container className="py-8">
      <HashToQuery rules={[{ hash: "k-", param: "komisia" }]} path={path} />
      <SectionTabs current="/komisii" label={tl("sections")} names={{ acts: tn("acts"), committees: tn("committees"), coverage: tn("coverage") }} />
      <ListTitle count={matched.length === all.length ? all.length : `${matched.length} / ${all.length}`}>{chosen ? chosen.name : t("title")}</ListTitle>

      <FilterForm key={JSON.stringify(query)} action={path} label={tl("filters")} className="mt-4">
        <FilterSelect name="komisia" label={tl("komisia")} value={filter.komisia} all={tl("all")} options={lists.map((l) => ({ value: l.id, label: l.name }))} />
        <FilterSelect name="akt" label={tl("akt")} value={filter.akt} all={tl("all")} options={actChoices.map((a) => ({ value: a.slug, label: a.short }))} />
        {tiers.length > 1 ? (
          <FilterSelect
            name="problemi"
            label={tl("tier")}
            value={filter.tier ? problemi : undefined}
            all={tl("all")}
            options={[...(tiers.includes("proven") ? [{ value: "yurist", label: tt("proven") }] : []), { value: "veroyatno", label: tt("probable") }]}
          />
        ) : null}
        <FilterSelect name="godina" label={tl("godinaBroken")} value={filter.godina} all={tl("all")} options={years.map((y) => ({ value: y, label: y }))} />
        <noscript>
          <button type="submit" className="h-9 rounded-md border border-border px-3 text-[13px]">{tl("apply")}</button>
        </noscript>
        {isFiltered(query) ? <Link href="/komisii" className="mc-link ml-1 text-[13px] text-text-secondary">{tl("clear")}</Link> : null}
      </FilterForm>

      {chosen ? (
        <div className="mt-4 flex flex-wrap items-center gap-3 text-[13px] text-text-secondary">
          <span>{t("summary", { breaks: chosen.total, acts: chosen.acts.length })}</span>
          <a href={chosen.url} className="mc-link" rel="noopener">parliament.bg</a>
          <CopyButton text={committeeMarkdown(chosen, lang, asOf, (k) => tk(k))} label={t("copy")} done={t("copied")} failed={t("copyFailed")} />
          <a href={`/api/v1/digest?committee=${chosen.id}&lang=${lang}`} className="vx-clamp inline-flex h-9 items-center border border-input px-3.5 text-[13px] font-medium text-text-primary hover:bg-surface-muted">
            {t("digest")}
          </a>
        </div>
      ) : !isFiltered(query) ? (
        <div className="mt-5 overflow-x-auto">
          <table className="w-full max-w-3xl border-collapse text-[13.5px]" data-committees={lists.length}>
            <thead>
              <tr className="border-b border-border">
                <th scope="col" className={`${cell} vx-eyebrow text-left font-normal`}>{tl("komisia")}</th>
                <th scope="col" className={`${cell} vx-eyebrow text-right font-normal`}>{tn("acts")}</th>
                <th scope="col" className={`${cell} vx-eyebrow text-right font-normal`}>{tt("probable")}</th>
                <th scope="col" className={`${cell} vx-eyebrow text-right font-normal`}>{tt("signal")}</th>
              </tr>
            </thead>
            <tbody>
              {lists.map((l) => (
                <tr key={l.id} className="border-b border-border-faint">
                  <td className={cell}><Link href={`/komisii?komisia=${l.id}`} className="hover:underline">{l.name}</Link></td>
                  <td className={`${cell} text-right font-mono tabular`}>{l.acts.length}</td>
                  <td className={`${cell} text-right font-mono tabular ${l.total ? "" : "text-text-tertiary"}`}>{l.total}</td>
                  <td className={`${cell} text-right font-mono tabular text-text-secondary`}>{l.acts.reduce((n, a) => n + a.signals, 0)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}

      <div className="mt-6 overflow-x-auto">
        <table className="w-full min-w-[760px] border-collapse text-[14px]">
          <thead className="sticky top-0 z-10 bg-background">
            <tr className="border-b border-border">
              {(["reference", "kind", "tier", "since", "dv", ...(chosen ? [] : ["committee"])] as const).map((c) => (
                <th key={c} scope="col" className={`${cell} vx-eyebrow whitespace-nowrap text-left font-normal`}>{t(`col.${c}`)}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {paged.rows.map((r) => (
              <tr key={r.finding.id} className="border-b border-border-faint align-baseline hover:bg-surface-muted">
                <td className={cell}>
                  <Link href={`/nahodka/${r.finding.id}`} className="hover:underline">{r.finding.src.label} → {r.finding.tgt.label}</Link>
                </td>
                <td className={`${cell} text-[13px] text-text-secondary`}>{tk(r.finding.kind)}</td>
                <td className={`${cell} whitespace-nowrap`}><TierMark tier={r.finding.tier} label={tt(r.finding.tier)} /></td>
                <td className={`${cell} whitespace-nowrap font-mono text-[12px] tabular text-text-secondary`}>{r.finding.brokenSince ? formatDate(r.finding.brokenSince.date, lang) : "–"}</td>
                <td className={`${cell} whitespace-nowrap font-mono text-[12px] tabular text-text-secondary`} title={r.finding.brokenSince?.cause?.dv ? formatDv(r.finding.brokenSince.cause.dv, lang) : undefined}>
                  {r.finding.brokenSince?.cause?.dv ? `бр. ${r.finding.brokenSince.cause.dv.number}/${r.finding.brokenSince.cause.dv.year}` : "–"}
                </td>
                {chosen ? null : (
                  <td className={`${cell} text-[13px] text-text-secondary`}>
                    <Link href={hrefWith("/komisii", query, { komisia: r.committee, akt: undefined })} className="hover:underline">{r.committeeName}</Link>
                  </td>
                )}
              </tr>
            ))}
            {paged.rows.length === 0 ? (
              <tr>
                <td colSpan={6} className="py-6 text-center text-text-secondary">{tl("empty")}</td>
              </tr>
            ) : null}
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
      <p className="mt-10 max-w-2xl text-[12.5px] text-text-tertiary">
        {t("basis", { assembly: COMMITTEES.assembly, date: formatDate(asOf, lang) })} {t("footer")}
      </p>
    </Container>
  );
}

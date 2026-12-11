// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Unit } from "@murtvi/schema";
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Container } from "@/components/marks";
import { Link } from "@/i18n/navigation";
import { getAct, getIndex } from "@/lib/data";
import { PrintButton } from "@/components/print-button";
import { formatDate, formatDv, localePath, SITE_URL } from "@/lib/format";
import { dvIssueUrl } from "@/lib/legal/check";
import { splitRuns } from "@/lib/legal/highlight";
import { referenceStateAt, referenceLiveAt, resolveDay, versionAt } from "@/lib/legal/timeline";
import type { Lang } from "@/lib/trust";
import { actTitle, targetHrefs, targetsFor } from "@/lib/view";

/** Rendered per request: the day comes from `?den=`. */
export const dynamic = "force-dynamic";

type Params = Promise<{ locale: string; slug: string }>;
type Search = Promise<{ den?: string | string[] }>;

const key = (r: { act: string; slug: string }) => `${r.act}/${r.slug}`;
const STRUCTURE = new Set(["part", "division", "chapter", "section"]);

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { locale, slug } = await params;
  const act = getAct(slug);
  if (!act) return {};
  const t = await getTranslations({ locale, namespace: "reader" });
  return { title: t("title", { act: act.summary.short }), alternates: { canonical: localePath(locale as Lang, `/akt/${slug}/tekst`) } };
}

/**
 * The act as a readable text on one day (#42): every provision in force, in document order,
 * every reference a link coloured by its verdict on that day. Server-rendered, no client code,
 * so it prints and works without JavaScript.
 */
export default async function Reader({ params, searchParams }: { params: Params; searchParams: Search }) {
  const { locale, slug } = await params;
  setRequestLocale(locale);
  const act = getAct(slug);
  if (!act) notFound();
  const lang = locale as Lang;
  const t = await getTranslations("reader");
  const ts = await getTranslations("status");
  const index = getIndex();
  const den = (await searchParams).den;
  const day = resolveDay(Array.isArray(den) ? den[0] : den, index.asOf);
  const dayQuery = day === index.asOf ? "" : `?den=${day}`;

  const refsBySrc = new Map<string, typeof act.references>();
  for (const r of act.references) {
    if (!referenceLiveAt(r, day)) continue;
    const list = refsBySrc.get(r.src.slug) ?? [];
    list.push(r);
    refsBySrc.set(r.src.slug, list);
  }
  const targets = targetsFor(act.references);
  const hrefs = targetHrefs(act.references);
  const last = [...act.timeline].reverse().find((e) => e.dv.date <= day);
  const prefix = localePath(lang, "").replace(/\/$/, "");
  const base = `${prefix}/akt/${slug}`;
  const depthOf = (u: Unit) => u.path.filter((s) => !STRUCTURE.has(s.t)).length - 1;

  return (
    <Container className="py-14 print:py-0">
      <p className="vx-eyebrow print:hidden">
        <Link href={`/akt/${slug}`} className="mc-link">{act.summary.short}</Link> · {t("eyebrow")}
      </p>
      <h1 className="mt-2 max-w-4xl text-[length:var(--text-display-sm)]">{actTitle(act, lang)}</h1>
      <p className="mt-3 text-[14px] text-text-secondary">
        {t("onDay", { date: formatDate(day, lang) })}
        {last ? (
          <>
            {" · "}
            {t("lastChange")}{" "}
            {dvIssueUrl(last.dv) ? <a href={dvIssueUrl(last.dv)} className="mc-link" rel="noopener nofollow">{formatDv(last.dv, lang)}</a> : formatDv(last.dv, lang)}
          </>
        ) : null}
      </p>
      <form method="get" action={localePath(lang, `/akt/${slug}/tekst`)} className="mt-4 flex items-end gap-3 print:hidden">
        <label>
          <span className="vx-eyebrow">{t("dateLabel")}</span>
          <input
            type="date"
            name="den"
            defaultValue={day}
            className="vx-clamp mt-1 block h-10 border border-input bg-background px-3 font-mono text-[13px] tabular outline-none focus-visible:border-text-primary"
          />
        </label>
        <button type="submit" className="vx-clamp inline-flex h-10 items-center border border-input px-4 text-[13px] font-medium hover:bg-surface-muted">
          {t("show")}
        </button>
        <PrintButton label={t("print")} />
        <Link href={`/akt/${slug}/izmenenia`} className="mc-link ml-auto text-[13px]">{t("changes")}</Link>
      </form>
      <p className="mt-4 max-w-3xl text-[12.5px] text-text-tertiary">{t("note", { asOf: formatDate(index.asOf, lang) })}</p>

      <article className="mt-10 max-w-3xl" lang="bg">
        {act.units.map((u) => {
          if (u.path.length === 0) return null;
          const v = versionAt(u, day);
          const kind = u.path.at(-1)!.t;
          if (STRUCTURE.has(kind)) {
            if (!v && !u.heading) return null;
            return (
              <h2 key={u.slug} id={u.slug} className="rd-h">
                <span>{u.label}</span>
                {u.heading}
              </h2>
            );
          }
          if (!v || v.status === "pending") return null;
          const depth = Math.min(4, Math.max(0, depthOf(u)));
          const isArticle = kind === "art" || kind === "sec";
          const cls = `rd-u${isArticle ? " rd-a" : ""}${depth ? ` rd-${depth}` : ""}`;
          // Plain anchors, not client links: thousands of them would bloat the RSC payload.
          const label = <a href={`${base}/${u.slug}${dayQuery}`}>{u.label.split(", ").at(-1)}</a>;
          if (v.status === "repealed" || v.status === "voided") {
            return (
              <p key={u.slug} id={u.slug} className={`${cls} rd-x`}>
                {label} ({v.status === "repealed" ? t("repealed") : t("voided")})
              </p>
            );
          }
          const refs = refsBySrc.get(u.slug) ?? [];
          const runs = splitRuns(
            v.text ?? "",
            refs.map((r) => ({
              quote: r.quote,
              hint: r.start !== undefined && r.end !== undefined ? { start: r.start, end: r.end } : undefined,
              mark: { ref: r, ...referenceStateAt(r, act.findings, targets[key(r.tgt)], day) },
            })),
          );
          return (
            <p key={u.slug} id={u.slug} className={cls}>
              {label}
              {u.heading && isArticle ? <b>{u.heading}</b> : null}
              {v.text ? " " : null}
              {runs.map((run, i) => {
                if (!run.mark) return run.text;
                const { ref, state, finding } = run.mark;
                const href = finding ? `${prefix}/nahodka/${finding.id}` : hrefs[key(ref.tgt)] ? `${prefix}${hrefs[key(ref.tgt)]}${dayQuery}` : undefined;
                const title = `${ref.tgt.label} — ${ts(state)}`;
                return href ? (
                  <a key={i} href={href} className={`mc-ref mc-ref--${state}`} title={title}>
                    {run.text}
                  </a>
                ) : (
                  <span key={i} className={`mc-ref mc-ref--${state}`} title={title}>{run.text}</span>
                );
              })}
            </p>
          );
        })}
      </article>

      {/* Printed only: where the text comes from, so a printout can be checked against the ДВ. */}
      <section className="mt-10 hidden border-t border-border pt-4 text-[11px] leading-snug print:block" lang="bg">
        <p>
          {t("permalink")}: {SITE_URL}
          {base}/tekst?den={day}
        </p>
        <p>
          {t("printedData", { asOf: formatDate(index.asOf, lang) })}
        </p>
        <p className="mt-2 font-medium">{t("sources")}</p>
        <ol className="mt-1 columns-2 gap-6">
          {act.timeline
            .filter((e) => e.dv.date <= day)
            .map((e) => (
              <li key={`${e.dv.year}-${e.dv.number}`}>
                {formatDv(e.dv, lang)}
                {dvIssueUrl(e.dv) ? ` — ${dvIssueUrl(e.dv)}` : ""}
              </li>
            ))}
        </ol>
      </section>
    </Container>
  );
}

// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Act, Finding, Reference, Unit } from "@murtvi/schema";
import { getTranslations } from "next-intl/server";
import { Link } from "@/i18n/navigation";
import { formatDate, formatDv } from "@/lib/format";
import { findingActiveAt, versionAt, type RefState } from "@/lib/legal/timeline";
import { groupProblems, shortLabel, type ProblemGroup } from "@/lib/problem";
import type { Lang } from "@/lib/trust";

import { StateMark, TierMark } from "./marks";

type Targets = Record<string, Pick<Unit, "versions">>;
const key = (r: { act: string; slug: string }) => `${r.act}/${r.slug}`;

const RANK: Record<string, number> = { proven: 0, probable: 1, signal: 2 };
/** The strongest tier among a provision's problems: one mark for all of them. */
const worst = (fs: Finding[]) => fs.reduce((a, f) => ((RANK[f.tier] ?? 3) < (RANK[a] ?? 3) ? f.tier : a), fs[0]!.tier);

function activeFindings(findings: Finding[], refs: Reference[], targets: Targets, day: string) {
  const byId = new Map(refs.map((r) => [r.id, r]));
  return findings.filter((f) => findingActiveAt(f, byId.get(f.reference), targets[key(f.tgt)], day));
}

/** A link on the act page that keeps the chosen day (`?den=`), as DayLink does in the browser. */
function dayHref(href: string, day: string, asOf: string): string {
  return day && day !== asOf && !href.includes("?") ? `${href}?den=${day}` : href;
}

/**
 * Structure tree: chapters → provisions, each with its status and open defects on the day. Drawn on
 * the server for the chosen day (docs/DESIGN.md „Performance budget“): the browser gets HTML, not
 * the act.
 */
export async function ActTree({ act, targets, day, asOf }: { act: Pick<Act, "units" | "findings" | "references" | "summary">; targets: Targets; day: string; asOf: string }) {
  const t = await getTranslations("status");
  const tk = await getTranslations("kind");
  const ta = await getTranslations("act");
  const active = activeFindings(act.findings, act.references, targets, day);
  const roots = act.units.filter((u) => !u.parent);
  // one pass, not one scan of every unit per unit (ЗДвП has thousands)
  const byParent = new Map<string, Unit[]>();
  for (const u of act.units) {
    if (!u.parent) continue;
    const list = byParent.get(u.parent);
    if (list) list.push(u);
    else byParent.set(u.parent, [u]);
  }
  const kids = (slug: string) => byParent.get(slug) ?? [];

  const Item = ({ u, depth }: { u: Unit; depth: number }) => {
    const v = versionAt(u, day);
    const isContainer = u.path.at(-1)?.t === "chapter" || (u.heading && !v?.text && kids(u.slug).length > 0);
    const defects = active.filter((f) => f.src.slug === u.slug || f.src.slug.startsWith(`${u.slug}/`));
    const status = v?.status ?? "absent";
    const state: RefState = status === "live" ? "ok" : status === "pending" ? "signal" : "defect";
    const children = kids(u.slug);
    return (
      <li>
        {isContainer ? (
          <p className="mt-4 text-[13px] font-medium text-text-primary">
            <span className="t-meta text-text-tertiary">{u.label}</span> {u.heading}
          </p>
        ) : (
          <div className="flex items-center justify-between gap-3 border-b border-border-faint py-1.5" style={{ paddingLeft: depth * 16 }}>
            <Link href={dayHref(`/akt/${act.summary.slug}/${u.slug}`, day, asOf)} prefetch={false} className="text-[14px] hover:underline">
              {u.label}
              {u.heading ? <span className="ml-2 text-text-tertiary">{u.heading}</span> : null}
            </Link>
            <span className="flex items-center gap-3">
              {defects.length ? (
                <TierMark tier={worst(defects)} label={defects.length === 1 ? tk(defects[0]!.kind) : ta("treeProblems", { count: defects.length })} className="!normal-case" />
              ) : null}
              {status !== "live" ? <StateMark state={state} label={t(status)} /> : null}
            </span>
          </div>
        )}
        {children.length ? (
          <ul>
            {children.map((c) => (
              <Item key={c.slug} u={c} depth={isContainer ? depth : depth + 1} />
            ))}
          </ul>
        ) : null}
      </li>
    );
  };

  // Top-level chapters fold: a long act is a list of chapters, each opened when needed. A chapter
  // with a problem on the day starts open.
  const under = (slug: string): Unit[] => kids(slug).flatMap((c) => [c, ...under(c.slug)]);
  const isChapter = (u: Unit) => u.path.at(-1)?.t === "chapter" || (Boolean(u.heading) && kids(u.slug).length > 0 && !versionAt(u, day)?.text);
  return (
    <ul aria-label={act.summary.short}>
      {roots.map((u) => {
        if (!isChapter(u)) return <Item key={u.slug} u={u} depth={0} />;
        const inside = under(u.slug);
        const slugs = new Set([u.slug, ...inside.map((c) => c.slug)]);
        const problems = active.filter((f) => slugs.has(f.src.slug) || [...slugs].some((x) => f.src.slug.startsWith(`${x}/`))).length;
        const provisions = inside.filter((c) => !isChapter(c)).length;
        return (
          <li key={u.slug} className="border-b border-border-faint">
            <details open={problems > 0}>
              <summary className="flex cursor-pointer items-baseline justify-between gap-3 py-2.5 text-[13.5px]">
                <span>
                  <span className="t-meta text-text-tertiary">{u.label}</span>{" "}
                  <span className="font-medium">{u.heading}</span>
                </span>
                <span className="shrink-0 text-[12.5px] tabular text-text-secondary">
                  {ta("chapterCount", { provisions, problems })}
                </span>
              </summary>
              <ul className="pb-3">
                {kids(u.slug).map((c) => (
                  <Item key={c.slug} u={c} depth={0} />
                ))}
              </ul>
            </details>
          </li>
        );
      })}
    </ul>
  );
}

/** How many problem rows the list shows before „Покажете още“. */
export const LIST_FIRST = 12;

/**
 * The act's problems that apply on the chosen day, drawn on the server: one row per citing
 * provision, kind and cited act (lib/problem.ts groupProblems), the first {@link LIST_FIRST}
 * rows open and the rest one click away, so a long list never pushes the act below the fold.
 */
export async function ActFindings({ act, targets, lang, day, asOf }: { act: Pick<Act, "findings" | "references" | "summary">; targets: Targets; lang: Lang; day: string; asOf: string }) {
  const t = await getTranslations("act");
  const tt = await getTranslations("tier");
  const tk = await getTranslations("kind");
  const TIER_RANK: Record<string, number> = { proven: 0, probable: 1, signal: 2 };
  const active = activeFindings(act.findings, act.references, targets, day).sort((a, b) => (TIER_RANK[a.tier] ?? 3) - (TIER_RANK[b.tier] ?? 3));
  const groups = groupProblems(active);
  const short = (label: string) => shortLabel(label, act.summary.short);
  const Row = ({ g }: { g: ProblemGroup<Finding> }) => {
    const f = g.first;
    const n = g.items.length;
    const last = g.items.at(-1)!;
    return (
      <li className="py-2.5">
        <div className="grid gap-1 sm:grid-cols-[8.5rem_1fr_auto] sm:items-baseline sm:gap-4">
          <TierMark tier={f.tier} label={tt(f.tier)} />
          <div className="min-w-0 text-[14px]">
            <Link href={dayHref(`/nahodka/${f.id}`, day, asOf)} prefetch={false} className="hover:underline">
              <span className="text-text-primary">{short(f.src.label)}</span>
              <span className="text-text-tertiary"> → </span>
              <span>{n > 1 ? `${short(f.tgt.label)} … ${short(last.tgt.label)}` : short(f.tgt.label)}</span>
            </Link>
            <span className="ml-2 t-label text-text-secondary">
              {tk(f.kind)}
              {n > 1 ? ` · ${t("groupCount", { count: n })}` : ""}
            </span>
          </div>
          <span className="font-mono text-[11px] tabular text-text-tertiary">{f.brokenSince ? formatDate(f.brokenSince.date, lang) : ""}</span>
        </div>
        {n > 1 ? (
          <details className="mt-1 sm:ml-[9.5rem]">
            <summary className="cursor-pointer t-label text-text-secondary hover:text-text-primary">{t("groupShow", { count: n })}</summary>
            <ul className="mt-1 columns-1 gap-6 t-label sm:columns-2">
              {g.items.map((x) => (
                <li key={x.id} className="py-0.5">
                  <Link href={dayHref(`/nahodka/${x.id}`, day, asOf)} prefetch={false} className="mc-link">{short(x.tgt.label)}</Link>
                </li>
              ))}
            </ul>
          </details>
        ) : null}
      </li>
    );
  };
  const first = groups.slice(0, LIST_FIRST);
  const rest = groups.slice(LIST_FIRST);
  return (
    <section id="findings" aria-labelledby="findings-h" className="scroll-mt-24">
      <h2 id="findings-h" className="t-heading">
        {t("findingsOnDay", { date: formatDate(day, lang) })}
      </h2>
      {active.length === 0 ? (
        <p className="mt-3 text-[14px] text-text-secondary">{t("noFindings")}</p>
      ) : (
        <>
          <ul className="mt-3 divide-y divide-border border-y border-border">
            {first.map((g) => (
              <Row key={g.key} g={g} />
            ))}
          </ul>
          {rest.length ? (
            <details className="border-b border-border">
              <summary className="flex min-h-10 cursor-pointer items-center t-label text-text-secondary hover:text-text-primary">{t("moreProblems", { count: rest.length })}</summary>
              <ul className="divide-y divide-border border-t border-border">
                {rest.map((g) => (
                  <Row key={g.key} g={g} />
                ))}
              </ul>
            </details>
          ) : null}
        </>
      )}
    </section>
  );
}

/** How many ДВ issues the list shows before the link to all of them. */
export const TIMELINE_FIRST = 6;

/**
 * The ДВ issues that touched the act, newest first: each row says what the issue did and offers
 * the two things a reader does with it (see the change, see the act on that day). The rest are on
 * /izmenenia.
 */
export async function TimelineStrip({ act, effective: eff0, lang, day, asOf }: { act: Pick<Act, "timeline" | "summary">; effective: Record<string, string>; lang: Lang; day: string; asOf: string }) {
  const t = await getTranslations("act");
  const tc = await getTranslations("changes");
  const slug = act.summary.slug;
  const tl = [...act.timeline].reverse();
  if (!tl.length) return null;
  const effective = (dv: { year: number; number: number; date: string }) => eff0[`${dv.year}-${dv.number}`] ?? dv.date;
  return (
    <section id="timeline" aria-labelledby="timeline-h" className="scroll-mt-24">
      <h2 id="timeline-h" className="t-heading">{t("timeline")}</h2>
      <ol className="mt-3 divide-y divide-border border-y border-border" aria-label={t("timelineLabel")}>
        {tl.slice(0, TIMELINE_FIRST).map((e) => {
          const eff = effective(e.dv);
          const shown = eff > asOf ? asOf : eff;
          return (
            <li
              key={`${e.dv.year}-${e.dv.number}`}
              className="grid gap-1 py-2.5 sm:grid-cols-[11rem_1fr_auto] sm:items-baseline sm:gap-4"
              aria-current={shown === day && day !== asOf ? "true" : undefined}
            >
              <span className="font-mono text-[12px] tabular text-text-primary">
                {formatDv(e.dv, lang)}
                <span className="block text-[11px] text-text-tertiary">{formatDate(e.dv.date, lang)}</span>
              </span>
              <span className="text-[13.5px] text-text-secondary">{e.change}</span>
              <span className="flex flex-wrap gap-x-4 gap-y-1 t-label">
                {e.dv.number ? (
                  <Link prefetch={false} href={`/akt/${slug}/izmenenia/${e.dv.year}-${e.dv.number}`} className="mc-link">{tc("open")}</Link>
                ) : null}
                <Link prefetch={false} scroll={false} href={dayHref(`/akt/${slug}`, shown, asOf)} className="mc-link">{t("textOnDay", { date: formatDate(shown, lang) })}</Link>
              </span>
            </li>
          );
        })}
      </ol>
      <p className="mt-2 t-label">
        <Link href={`/akt/${slug}/izmenenia`} className="mc-link">{t("allChanges", { count: tl.length })}</Link>
      </p>
    </section>
  );
}

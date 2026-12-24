// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Act, Finding, Reference, Unit } from "@murtvi/schema";
import { getTranslations } from "next-intl/server";
import { Link } from "@/i18n/navigation";
import { formatDate, formatDv } from "@/lib/format";
import { findingActiveAt, versionAt, type RefState } from "@/lib/legal/timeline";
import type { Lang } from "@/lib/trust";

import { StateMark, TierMark } from "./marks";

type Targets = Record<string, Pick<Unit, "versions">>;
const key = (r: { act: string; slug: string }) => `${r.act}/${r.slug}`;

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
              {defects.map((f) => (
                <TierMark key={f.id} tier={f.tier} label={tk(f.kind)} className="!normal-case" />
              ))}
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

/** The act's problems that apply on the chosen day, drawn on the server. */
export async function ActFindings({ act, targets, lang, day, asOf }: { act: Pick<Act, "findings" | "references">; targets: Targets; lang: Lang; day: string; asOf: string }) {
  const t = await getTranslations("act");
  const tt = await getTranslations("tier");
  const tk = await getTranslations("kind");
  const TIER_RANK: Record<string, number> = { proven: 0, probable: 1, signal: 2 };
  const active = activeFindings(act.findings, act.references, targets, day).sort((a, b) => (TIER_RANK[a.tier] ?? 3) - (TIER_RANK[b.tier] ?? 3));
  return (
    <section id="findings" aria-labelledby="findings-h" className="scroll-mt-20">
      <h2 id="findings-h" className="t-heading">
        {t("findingsOnDay", { date: formatDate(day, lang) })}
      </h2>
      {active.length === 0 ? (
        <p className="mt-3 text-[14px] text-text-secondary">{t("noFindings")}</p>
      ) : (
        <ul className="mt-4 divide-y divide-border border-y border-border">
          {active.map((f) => (
            <li key={f.id} className="grid gap-1 py-3 sm:grid-cols-[9rem_1fr_auto] sm:items-center sm:gap-4">
              <TierMark tier={f.tier} label={tt(f.tier)} />
              <Link href={dayHref(`/nahodka/${f.id}`, day, asOf)} prefetch={false} className="text-[14px] hover:underline">
                <span className="text-text-primary">{f.src.label}</span>
                <span className="text-text-tertiary"> → </span>
                <span>{f.tgt.label}</span>
                <span className="ml-2 text-text-secondary">· {tk(f.kind)}</span>
              </Link>
              <span className="font-mono text-[11px] tabular text-text-tertiary">{f.brokenSince ? formatDate(f.brokenSince.date, lang) : ""}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

/** Amendment timeline strip: every ДВ issue that touched the act, positioned in time; each opens the act on its day. */
export async function TimelineStrip({ act, effective: eff0, lang, day, asOf }: { act: Pick<Act, "timeline" | "summary">; effective: Record<string, string>; lang: Lang; day: string; asOf: string }) {
  const t = await getTranslations("act");
  const tc = await getTranslations("changes");
  const slug = act.summary.slug;
  const tl = act.timeline;
  if (!tl.length) return null;
  const t0 = Date.parse(tl[0]!.dv.date);
  const t1 = Math.max(Date.parse(tl.at(-1)!.dv.date), Date.parse(day));
  const pos = (d: string) => (t1 === t0 ? 0 : ((Date.parse(d) - t0) / (t1 - t0)) * 100);
  const effective = (dv: { year: number; number: number; date: string }) => eff0[`${dv.year}-${dv.number}`] ?? dv.date;
  return (
    <section aria-labelledby="timeline-h">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h2 id="timeline-h" className="t-heading">
          {t("timeline")}
        </h2>
        <Link href={`/akt/${slug}/izmenenia`} className="mc-link text-[13px]">{tc("all")}</Link>
      </div>
      <div className="relative mt-6 h-10" aria-hidden="true">
        <div className="absolute inset-x-0 top-4 h-px bg-border-strong" />
        {tl.map((e) => (
          <span key={`${e.dv.year}-${e.dv.number}`} className="absolute top-2 h-5 w-px bg-text-secondary" style={{ left: `${pos(e.dv.date)}%` }} />
        ))}
        <span className="absolute top-1 size-[9px] -translate-x-1/2 rotate-45 border border-text-primary bg-background" style={{ left: `${Math.min(100, pos(day))}%` }} />
      </div>
      <ol className="mt-2 grid gap-2 sm:grid-cols-2 lg:grid-cols-4" aria-label={t("timelineLabel")}>
        {tl.map((e) => {
          const eff = effective(e.dv);
          const isCurrent = eff <= day;
          return (
            <li key={`${e.dv.year}-${e.dv.number}`}>
              <Link
                href={dayHref(`/akt/${slug}`, eff > asOf ? asOf : eff, asOf)}
                scroll={false}
                prefetch={false}
                aria-current={isCurrent && eff === day ? "true" : undefined}
                className={`block w-full rounded-[var(--radius-md)] border p-3 text-left text-[13px] transition-colors hover:bg-surface-muted ${isCurrent ? "border-border-strong" : "border-border opacity-70"}`}
              >
                <span className="block font-mono text-[11.5px] tabular text-text-primary">{formatDv(e.dv, lang)}</span>
                <span className="block font-mono text-[10.5px] text-text-tertiary">{formatDate(e.dv.date, lang)}</span>
                <span className="mt-1 block text-text-secondary">{e.change}</span>
              </Link>
              {e.dv.number ? (
                <Link prefetch={false} href={`/akt/${slug}/izmenenia/${e.dv.year}-${e.dv.number}`} className="mc-link mt-1 inline-block text-[12px]">
                  {tc("open")}
                </Link>
              ) : null}
            </li>
          );
        })}
      </ol>
    </section>
  );
}

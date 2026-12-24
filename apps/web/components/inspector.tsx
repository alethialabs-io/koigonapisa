// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import type { Finding, Reference, Unit, Version } from "@murtvi/schema";
import { useTranslations } from "next-intl";
import { formatCause, formatDate } from "@/lib/format";
import { latinLookalikes } from "@/lib/legal/homoglyph";
import { splitRuns } from "@/lib/legal/highlight";
import { findingActiveAt, referenceStateAt, versionAt, type RefState } from "@/lib/legal/timeline";
import { kernelOkOn, refKernel } from "@/lib/legal/ref-kernel";
import { kernelVerdictWord, refTrustBoundary, trustBoundary, type Lang } from "@/lib/trust";
import { DayLink, useDay } from "./day";
import { StateMark, TierMark } from "./marks";

export interface InspectorProps {
  lang: Lang;
  actSlug: string;
  units: Unit[];
  references: Reference[];
  findings: Finding[];
  /** Versions of every cited unit present in the dataset, keyed `act/slug`. */
  targets: Record<string, Pick<Unit, "versions">>;
  /** Page path of every cited unit we publish, keyed `act/slug`. */
  targetHref: Record<string, string>;
}

const key = (r: { act: string; slug: string }) => `${r.act}/${r.slug}`;

function VersionStatus({ v }: { v: Version | undefined }) {
  const t = useTranslations("status");
  const status = v?.status ?? "absent";
  const state: RefState = status === "live" ? "ok" : status === "pending" ? "signal" : "defect";
  return <StateMark state={state} label={t(status)} />;
}

function ProvisionText({ unit, props, day }: { unit: Unit; props: InspectorProps; day: string }) {
  const t = useTranslations("inspector");
  const ts = useTranslations("status");
  const v = versionAt(unit, day);
  const refs = props.references.filter((r) => r.src.slug === unit.slug && r.live.from <= day && (!r.live.to || day < r.live.to));
  const runs = splitRuns(
    v?.text ?? "",
    refs.map((r) => ({
      quote: r.quote,
      hint: r.start !== undefined && r.end !== undefined ? { start: r.start, end: r.end } : undefined,
      mark: { ref: r, ...referenceStateAt(r, props.findings, props.targets[key(r.tgt)], day), scope: refKernel(r, "").kind === "out-of-scope" },
    })),
  );
  return (
    <div className="border-l border-border pl-4">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <span className="font-mono text-[12px] text-text-secondary">{unit.label}</span>
        {unit.heading ? <span className="text-[13px] text-text-secondary">{unit.heading}</span> : null}
        <VersionStatus v={v} />
      </div>
      {v?.text ? (
        <p className="mc-text mt-2">
          {runs.map((run, i) => {
            if (!run.mark) return <span key={i}>{run.text}</span>;
            const { ref, state, finding, scope } = run.mark;
            // out of scope: judged by nothing, so never drawn or titled as in order
            const shown = !finding && scope ? "scope" : state;
            const href = finding ? `/nahodka/${finding.id}` : props.targetHref[key(ref.tgt)];
            const title = `${ref.tgt.label} — ${shown === "scope" ? ts("outOfScope") : ts(state)}`;
            const cls = `mc-ref mc-ref--${shown}`;
            return href ? (
              <DayLink key={i} href={href} className={cls} title={title} data-ref-state={shown}>
                {run.text}
              </DayLink>
            ) : (
              <span key={i} className={cls} title={title} data-ref-state={shown}>
                {run.text}
              </span>
            );
          })}
        </p>
      ) : (
        <p className="mt-2 text-[13px] text-text-tertiary">{v ? "" : t("noVersion")}</p>
      )}
    </div>
  );
}

export function FindingPanel({ f, lang }: { f: Finding; lang: Lang }) {
  const t = useTranslations("inspector");
  const tt = useTranslations("tier");
  const tk = useTranslations("kind");
  const tr = useTranslations("review");
  const tb = trustBoundary(f.kind, f.tier, lang, Boolean(f.proof));
  return (
    <article className="mc-panel p-5" aria-labelledby={`f-${f.id}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <TierMark tier={f.tier} label={tt(f.tier)} />
        <span className="font-mono text-[11px] text-text-tertiary">{f.id}</span>
      </div>
      <h3 id={`f-${f.id}`} className="mt-3 text-[17px] tracking-tight">
        {tk(f.kind)}: {f.src.label} → {f.tgt.label}
      </h3>
      <p className="mt-2 text-[14px] text-text-secondary">{f.explanation[lang]}</p>
      {f.brokenSince ? (
        <p className="mt-2 font-mono text-[12px] text-text-secondary">
          {t("since", { date: formatDate(f.brokenSince.date, lang) })}
          {f.brokenSince.cause ? ` · ${formatCause(f.brokenSince.cause, lang)}` : ""}
        </p>
      ) : null}

      <section className="mt-5" aria-label={t("proof")}>
        <p className="vx-eyebrow">{t("theorem")}</p>
        {f.proof ? (
          <>
            <pre className="mc-code mt-2">
              <code>{f.proof.statement}</code>
            </pre>
            <p className="mt-1 font-mono text-[11px] text-text-tertiary">
              {f.proof.module}
              {f.proof.leanVersion ? ` · Lean ${f.proof.leanVersion}` : ""}
              {f.proof.checked ? ` · ${t("checked")} ${f.proof.checked}` : ""}
            </p>
            {f.proof.source ? (
              <details className="mt-3">
                <summary className="cursor-pointer text-[13px] text-text-secondary hover:text-text-primary">{t("source")}</summary>
                <pre className="mc-code mt-2">
                  <code>{f.proof.source}</code>
                </pre>
              </details>
            ) : null}
            <p className="vx-eyebrow mt-4">{t("axioms")}</p>
            <pre className="mc-code mt-2">
              <code>
                {f.proof.axioms?.length
                  ? `'${f.proof.theorem}' depends on axioms: [${f.proof.axioms.join(", ")}]`
                  : `'${f.proof.theorem}' does not depend on any axioms`}
              </code>
            </pre>
          </>
        ) : (
          <p className="mt-2 text-[13px] text-text-tertiary">{t("noProof")}</p>
        )}
      </section>

      {f.anchors.length ? (
        <section className="mt-5" aria-label={t("anchors")}>
          <p className="vx-eyebrow">{t("anchors")}</p>
          <ul className="mt-2 space-y-2">
            {f.anchors.map((a, i) => (
              <li key={i} className="text-[13px]">
                <a href={a.url} className="mc-link" rel="noopener nofollow">
                  {a.fact ?? a.url}
                </a>
                <span className="ui-badge ml-2">{a.source}</span>
                {a.quote ? <blockquote className="mt-1 border-l border-border pl-3 text-text-secondary">„{a.quote}“</blockquote> : null}
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      <section className="mt-5 rounded-[var(--radius-md)] border border-border-strong bg-surface-sunken p-4" aria-label={t("trust")}>
        <p className="vx-eyebrow">{t("trust")}</p>
        <p className="mt-2 text-[13.5px]">
          {tb.proves.includes(":") ? (
            <>
              <strong className="font-medium">{tb.proves.split(":")[0]}:</strong>
              {tb.proves.slice(tb.proves.indexOf(":") + 1)}
            </>
          ) : (
            tb.proves
          )}
        </p>
        <p className="mt-1 text-[13.5px]">
          {/* A colon marks a lead-in („Lean does not prove: …“); the Bulgarian sentences have none. */}
          {tb.doesNotProve.includes(":") ? (
            <>
              <strong className="font-medium">{tb.doesNotProve.split(":")[0]}:</strong>
              {tb.doesNotProve.slice(tb.doesNotProve.indexOf(":") + 1)}
            </>
          ) : (
            tb.doesNotProve
          )}
        </p>
      </section>

      <div className="mt-4 flex flex-wrap gap-4 text-[13px]">
        <DayLink href={`/nahodka/${f.id}`} className="mc-link">
          {t("findingOf")} {f.id}
        </DayLink>
        <DayLink href={`/pregled?target=${encodeURIComponent(f.id)}`} className="mc-link">
          {tr("action")}
        </DayLink>
      </div>
    </article>
  );
}

/** Proof Inspector: provision text on the selected day (left), proofs and trust boundary (right). */
export function Inspector(props: InspectorProps) {
  const { day, asOf } = useDay();
  const t = useTranslations("inspector");
  const ts = useTranslations("status");
  const lang = props.lang;
  const [unit, ...children] = props.units;
  const refsById = new Map(props.references.map((r) => [r.id, r]));
  const active = props.findings.filter((f) => findingActiveAt(f, refsById.get(f.reference), props.targets[key(f.tgt)], day));
  const inactive = props.findings.filter((f) => !active.includes(f));
  if (!unit) return null;
  return (
    <div className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
      <section aria-labelledby="text-h">
        <p className="vx-eyebrow" id="text-h">
          {t("textAsOf", { date: formatDate(day, lang) })}
        </p>
        <div className="mt-4 space-y-5">
          <ProvisionText unit={unit} props={props} day={day} />
          {children.map((c) => (
            <ProvisionText key={c.slug} unit={c} props={props} day={day} />
          ))}
        </div>

        <div className="mt-6 flex flex-wrap gap-x-5 gap-y-1 text-[12px] text-text-secondary" aria-label={t("legend")}>
          <span>
            <span className="mc-ref mc-ref--ok">чл.</span> {t("legendOk")}
          </span>
          <span>
            <span className="mc-ref mc-ref--defect">чл.</span> {t("legendDefect")}
          </span>
          <span>
            <span className="mc-ref mc-ref--signal">чл.</span> {t("legendSignal")}
          </span>
          <span>
            <span className="mc-ref mc-ref--scope">чл.</span> {t("legendScope")}
          </span>
        </div>

        <h2 className="mt-10 text-[15px]">{t("references")}</h2>
        {props.references.length ? (
          <ul className="mt-3 divide-y divide-border border-y border-border">
            {props.references.map((r) => {
              const live = r.live.from <= day && (!r.live.to || day < r.live.to);
              const st = referenceStateAt(r, props.findings, props.targets[key(r.tgt)], day);
              const href = props.targetHref[key(r.tgt)];
              const k = refKernel(r, asOf);
              const tb = refTrustBoundary(k, lang);
              const scope = k.kind === "out-of-scope" && !st.finding;
              // what Lean proved about it on asOf, when that is not what the finding already says
              const leanNote = k.kind === "checked" && k.asOf === day && !st.finding ? k : undefined;
              return (
                <li key={r.id} className={`flex flex-wrap items-center justify-between gap-2 py-2 text-[13px] ${live ? "" : "opacity-50"}`}>
                  <span>
                    „{r.quote}“ →{" "}
                    {href ? (
                      <DayLink href={href} className="mc-link">
                        {r.tgt.label}
                      </DayLink>
                    ) : (
                      r.tgt.label
                    )}
                  </span>
                  <span className="flex items-center gap-3">
                    <span className="font-mono text-[11px] text-text-tertiary">
                      {formatDate(r.live.from, lang)} – {r.live.to ? formatDate(r.live.to, lang) : "…"}
                    </span>
                    {live && scope ? (
                      <span className="text-[12px] text-text-tertiary" title={`${tb.proves} ${tb.doesNotProve}`}>
                        {ts("outOfScope")}
                      </span>
                    ) : live ? (
                      <StateMark state={st.state} label={ts(st.state)} />
                    ) : null}
                    {live && leanNote ? (
                      <span
                        className="font-mono text-[10.5px] text-text-tertiary"
                        title={`${tb.proves} ${tb.doesNotProve}`}
                        data-kernel-verdict={leanNote.verdict}
                      >
                        {leanNote.verdict === "ok" ? t("leanOk") : t("leanVerdict", { verdict: kernelVerdictWord(leanNote.verdict, lang) })}
                      </span>
                    ) : null}
                  </span>
                </li>
              );
            })}
          </ul>
        ) : (
          <p className="mt-2 text-[13px] text-text-tertiary">{t("noReferences")}</p>
        )}
        {props.references.some((r) => kernelOkOn(refKernel(r, asOf), day)) ? (
          <p className="mt-3 text-[12.5px] text-text-secondary">{t("leanRefsNote", { date: formatDate(asOf, lang) })}</p>
        ) : null}

        <h2 className="mt-10 text-[15px]">{t("versions")}</h2>
        {[unit, ...children].map((u) => (
          <ol key={u.slug} className="mt-3 space-y-2" aria-label={`${t("versions")} ${u.label}`}>
            {u.versions.map((v, i) => {
              const current = versionAt(u, day) === v;
              return (
                <li key={i} className={`rounded-[var(--radius-md)] border p-3 text-[13px] ${current ? "border-border-strong bg-surface" : "border-border"}`} aria-current={current ? "true" : undefined}>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-mono text-[11.5px] tabular">
                      {u.label} · {formatDate(v.span.from, lang)} – {v.span.to ? formatDate(v.span.to, lang) : "…"}
                    </span>
                    <VersionStatus v={v} />
                  </div>
                  <p className="mt-1 text-text-secondary">
                    {t("cause")}: {formatCause(v.cause, lang)}
                  </p>
                  {v.text ? <p className="mt-1 text-text-tertiary">{latinLookalikes(v.text)}</p> : null}
                </li>
              );
            })}
          </ol>
        ))}
      </section>

      <section aria-label={t("proof")} className="space-y-6">
        {active.length ? (
          active.map((f) => <FindingPanel key={f.id} f={f} lang={lang} />)
        ) : (
          <p className="mc-panel p-5 text-[14px] text-text-secondary">{t("noActiveFinding")}</p>
        )}
        {inactive.length ? (
          <ul className="space-y-1 text-[13px] text-text-tertiary">
            {inactive.map((f) => (
              <li key={f.id}>
                <DayLink href={`/nahodka/${f.id}`} className="mc-link">
                  {f.id}
                </DayLink>
                {f.brokenSince ? ` · ${t("since", { date: formatDate(f.brokenSince.date, lang) })}` : ""}
              </li>
            ))}
          </ul>
        ) : null}
      </section>
    </div>
  );
}

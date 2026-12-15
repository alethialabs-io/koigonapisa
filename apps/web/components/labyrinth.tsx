// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { Input } from "@alethialabs/ui/input";
import { SegmentedControl } from "@alethialabs/ui/segmented-control";
import type { Unit } from "@murtvi/schema";
import { ChevronRight } from "lucide-react";
import { useTranslations } from "next-intl";
import dynamic from "next/dynamic";
import { useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useId, useMemo, useRef, useState, type KeyboardEvent, type MouseEvent, type ReactNode, type RefObject } from "react";
import {
  actOf,
  activeFindings,
  actsByDead,
  asTree,
  byId,
  emptyIndex,
  explore,
  hiddenCiters,
  parseFrom,
  searchProvisions,
  splitLabel,
  toggle,
  withSlice,
  type DayContext,
  type Exploration,
  type FindingLite,
  type PathIndex,
  type PathView,
  type Slice,
  type Step,
  type TreeItem,
} from "@/lib/labyrinth-paths";
import { parseCitation, type ActName } from "@/lib/legal/citation";
import type { RefState } from "@/lib/legal/timeline";
import { DayLink, useDay } from "./day";
import { StateMark } from "./marks";

const PathFlow = dynamic(() => import("./labyrinth-flow").then((m) => m.PathFlow), {
  ssr: false,
  loading: () => <div className="mc-panel h-[min(62vh,600px)] w-full" />,
});

export interface LabyrinthProps {
  acts: ActName[];
  /** Every finding, slimmed (lib/labyrinth-paths.ts findingLite). */
  findings: FindingLite[];
  /** Span and status of the units findings cite (lib/view.ts targetsFor). */
  targets: Record<string, Pick<Unit, "versions">>;
}

/**
 * /labirint: where a provision's references lead. `?from=` names the start (a provision, an act
 * or a finding); without it the page lists the acts with the most dead references. The
 * prerendered HTML is that list; the rest happens in the browser, one act's slice at a time.
 */
export function Labyrinth(props: LabyrinthProps) {
  return (
    <Suspense fallback={<Explorer {...props} from={null} />}>
      <FromUrl {...props} />
    </Suspense>
  );
}

function FromUrl(props: LabyrinthProps) {
  return <Explorer {...props} from={useSearchParams().get("from")} />;
}

/** Move to another start, keeping the day; Back in the browser returns to the last one. */
function go(from: string | null) {
  const url = new URL(window.location.href);
  if (from) url.searchParams.set("from", from);
  else url.searchParams.delete("from");
  // Provision ids keep their slashes in the address: ?from=zdsl/chl-84a/al-4.
  window.history.pushState(null, "", url.toString().replace(/%2F/gi, "/"));
}

function fromHref(from: string | null, day: string, asOf: string): string {
  const q = new URLSearchParams();
  if (from) q.set("from", from);
  if (day !== asOf) q.set("den", day);
  const s = q.toString().replace(/%2F/gi, "/");
  return s ? `?${s}` : "?";
}

/** A link to another start that stays on the page. */
function StartLink({ from, className, children, label }: { from: string | null; className?: string; children: ReactNode; label?: string }) {
  const { day, asOf } = useDay();
  const onClick = (e: MouseEvent<HTMLAnchorElement>) => {
    if (e.metaKey || e.ctrlKey || e.shiftKey || e.button !== 0) return;
    e.preventDefault();
    go(from);
  };
  return (
    <a href={fromHref(from, day, asOf)} onClick={onClick} className={className} aria-label={label}>
      {children}
    </a>
  );
}

const slices = new Map<string, Promise<Slice>>();

function fetchSlice(act: string): Promise<Slice> {
  let p = slices.get(act);
  if (!p) {
    p = fetch(`/api/labyrinth/${act}.json`).then((r) => {
      if (!r.ok) throw new Error(`${r.status}`);
      return r.json() as Promise<Slice>;
    });
    p.catch(() => slices.delete(act));
    slices.set(act, p);
  }
  return p;
}

function useSlices() {
  const [ix, setIx] = useState<PathIndex>(emptyIndex);
  const [failed, setFailed] = useState<ReadonlySet<string>>(new Set());
  const load = useCallback((act: string) => {
    fetchSlice(act).then(
      (s) => setIx((prev) => withSlice(prev, s)),
      () => setFailed((prev) => new Set([...prev, act])),
    );
  }, []);
  return { ix, failed, load };
}

function Explorer({ acts, findings, targets, from }: LabyrinthProps & { from: string | null }) {
  const { day } = useDay();
  const findingMap = useMemo(() => new Map(findings.map((f) => [f.id, f])), [findings]);
  const actSet = useMemo(() => new Set(acts.map((a) => a.slug)), [acts]);
  const ctx = useMemo<DayContext>(() => ({ day, findings: findingMap, targets }), [day, findingMap, targets]);
  const start = parseFrom(from, actSet, findingMap);
  const { ix, failed, load } = useSlices();
  const heading = useRef<HTMLHeadingElement>(null);
  const first = useRef(true);

  // After a move to another start, the reader lands on its heading (not at the top of the page).
  useEffect(() => {
    if (first.current) {
      first.current = false;
      return;
    }
    heading.current?.focus({ preventScroll: false });
  }, [from]);

  return (
    <div className="space-y-8">
      <Search acts={acts} ix={ix} load={load} />
      {start.type === "node" ? (
        <Path key={start.id} root={start.id} finding={start.finding} ix={ix} failed={failed} load={load} ctx={ctx} heading={heading} />
      ) : start.type === "act" ? (
        <ActStart act={acts.find((a) => a.slug === start.act)!} findings={findings} ctx={ctx} heading={heading} />
      ) : (
        <ActList acts={acts} findings={findings} ctx={ctx} heading={heading} />
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------------------------
// Search
// ---------------------------------------------------------------------------------------------

function Search({ acts, ix, load }: { acts: ActName[]; ix: PathIndex; load: (act: string) => void }) {
  const t = useTranslations("graph");
  const id = useId();
  const [q, setQ] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const parsed = useMemo(() => parseCitation(q, acts), [q, acts]);
  const want = parsed?.act;
  useEffect(() => {
    if (want) load(want);
  }, [want, load]);

  const options = useMemo(() => {
    const needle = q.trim().toLocaleLowerCase("bg");
    if (needle.length < 2) return [];
    const byAct = parsed
      ? []
      : acts
          .filter((a) => a.short.toLocaleLowerCase("bg").startsWith(needle) || a.title.toLocaleLowerCase("bg").includes(needle))
          .slice(0, 5)
          .map((a) => ({ value: a.slug, label: a.short, note: a.title }));
    const byProvision = parsed ? searchProvisions(ix, q, want, 8).map((p) => ({ value: p.id, label: p.label, note: "" })) : [];
    return [...byAct, ...byProvision];
  }, [q, parsed, want, acts, ix]);
  const waiting = Boolean(want && !ix.acts.has(want));
  const none = q.trim().length >= 2 && !waiting && options.length === 0;

  const pick = (value: string) => {
    setQ("");
    setOpen(false);
    go(value);
  };
  const onKey = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      setOpen(true);
      if (options.length) setActive((a) => (a + (e.key === "ArrowDown" ? 1 : options.length - 1)) % options.length);
    } else if (e.key === "Enter" && open && options[active]) {
      e.preventDefault();
      pick(options[active].value);
    } else if (e.key === "Escape") {
      setOpen(false);
    }
  };

  return (
    <div className="relative max-w-xl">
      <label htmlFor={`${id}-q`} className="mb-1.5 block text-[13px] text-text-secondary">
        {t("search")}
      </label>
      <Input
        id={`${id}-q`}
        type="search"
        role="combobox"
        autoComplete="off"
        aria-autocomplete="list"
        aria-expanded={open && options.length > 0}
        aria-controls={`${id}-list`}
        aria-activedescendant={open && options[active] ? `${id}-o${active}` : undefined}
        value={q}
        placeholder={t("searchPlaceholder")}
        onChange={(e) => {
          setQ(e.target.value);
          setActive(0);
          setOpen(true);
        }}
        onKeyDown={onKey}
        onBlur={() => setOpen(false)}
        onFocus={() => setOpen(true)}
        className="h-10 text-[15px]"
      />
      <ul
        id={`${id}-list`}
        role="listbox"
        aria-label={t("search")}
        hidden={!open || options.length === 0}
        className="absolute inset-x-0 top-full z-20 mt-1 max-h-80 overflow-auto border border-border bg-background py-1 shadow-md"
      >
        {options.map((o, i) => (
          <li
            key={o.value}
            id={`${id}-o${i}`}
            role="option"
            aria-selected={i === active}
            onMouseDown={(e) => e.preventDefault()}
            onClick={() => pick(o.value)}
            onMouseEnter={() => setActive(i)}
            className={`flex cursor-pointer items-baseline gap-3 px-3 py-1.5 text-[14px] ${i === active ? "bg-surface-muted" : ""}`}
          >
            <span>{o.label}</span>
            {o.note ? <span className="truncate text-[12px] text-text-tertiary">{o.note}</span> : null}
          </li>
        ))}
      </ul>
      <p className="mt-1.5 min-h-[1.25rem] text-[13px] text-text-tertiary" aria-live="polite">
        {waiting ? t("loading") : none ? t("noMatch") : ""}
      </p>
    </div>
  );
}

// ---------------------------------------------------------------------------------------------
// Starting points: all acts, one act
// ---------------------------------------------------------------------------------------------

type HeadingRef = RefObject<HTMLHeadingElement | null>;

const TH = "py-2 pr-4 text-left text-[12px] font-medium text-text-tertiary";
const NUM = "py-2 pr-4 text-right font-mono text-[13px] tabular-nums";

function ActList({ acts, findings, ctx, heading }: { acts: ActName[]; findings: FindingLite[]; ctx: DayContext; heading: HeadingRef }) {
  const t = useTranslations("graph");
  const rows = useMemo(() => actsByDead(activeFindings(findings, ctx)), [findings, ctx]);
  const name = new Map(acts.map((a) => [a.slug, a]));
  return (
    <section aria-labelledby="labyrinth-start">
      <h2 id="labyrinth-start" ref={heading} tabIndex={-1} className="text-xl tracking-tight outline-none">
        {t("acts")}
      </h2>
      <table className="mt-4 w-full max-w-3xl text-[14px]">
        <thead>
          <tr className="border-b border-border">
            <th scope="col" className={TH}>{t("act")}</th>
            <th scope="col" className={`${TH} text-right`}>{t("dead")}</th>
            <th scope="col" className={`${TH} text-right`}>{t("check")}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.act} className="border-b border-border-faint">
              <td className="py-2 pr-4">
                <StartLink from={r.act} className="group inline-flex items-baseline gap-2">
                  <span className="font-medium group-hover:underline">{name.get(r.act)?.short ?? r.act}</span>
                  <span className="hidden text-[13px] text-text-tertiary sm:inline">{name.get(r.act)?.title}</span>
                </StartLink>
              </td>
              <td className={NUM}>{r.dead}</td>
              <td className={`${NUM} text-text-secondary`}>{r.check}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

function stateLabel(t: (k: string) => string, step: Pick<Step, "state" | "tier">): string {
  if (step.state === "ok") return t("ok");
  if (step.state === "signal") return t("signal");
  return t(step.tier === "proven" ? "proven" : "probable");
}

function ActStart({ act, findings, ctx, heading }: { act: ActName; findings: FindingLite[]; ctx: DayContext; heading: HeadingRef }) {
  const t = useTranslations("graph");
  const rows = useMemo(
    () =>
      activeFindings(
        findings.filter((f) => f.act === act.slug),
        ctx,
      ).sort((a, b) => (a.tier === "signal" ? 1 : 0) - (b.tier === "signal" ? 1 : 0) || byId(a.src, b.src)),
    [findings, act.slug, ctx],
  );
  return (
    <section aria-labelledby="labyrinth-start">
      <StartLink from={null} className="mc-link text-[13px] text-text-secondary">
        {t("allActs")}
      </StartLink>
      <h2 id="labyrinth-start" ref={heading} tabIndex={-1} className="mt-2 text-xl tracking-tight outline-none">
        {act.title}
      </h2>
      <table className="mt-4 w-full max-w-4xl text-[14px]">
        <thead>
          <tr className="border-b border-border">
            <th scope="col" className={TH}>{t("from")}</th>
            <th scope="col" className={TH}>{t("to")}</th>
            <th scope="col" className={TH}>{t("state")}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((f) => (
            <tr key={f.id} className="border-b border-border-faint">
              <td className="py-2 pr-4">
                <StartLink from={f.id} className="hover:underline">
                  {splitLabel(f.srcLabel).head}
                </StartLink>
              </td>
              <td className="py-2 pr-4 text-text-secondary">{f.tgtLabel}</td>
              <td className="py-2 pr-4">
                <StateMark state={f.tier === "signal" ? "signal" : "defect"} label={stateLabel(t, { state: f.tier === "signal" ? "signal" : "defect", tier: f.tier })} />
              </td>
            </tr>
          ))}
          {rows.length === 0 ? (
            <tr>
              <td colSpan={3} className="py-6 text-[13px] text-text-secondary">
                {t("noDead")}
              </td>
            </tr>
          ) : null}
        </tbody>
      </table>
    </section>
  );
}

// ---------------------------------------------------------------------------------------------
// The path
// ---------------------------------------------------------------------------------------------

export interface PathActions {
  toggle: (id: string) => void;
  more: (id: string) => void;
  start: (id: string) => void;
}

function Path({
  root,
  finding,
  ix,
  failed,
  load,
  ctx,
  heading,
}: {
  root: string;
  finding?: string;
  ix: PathIndex;
  failed: ReadonlySet<string>;
  load: (act: string) => void;
  ctx: DayContext;
  heading: HeadingRef;
}) {
  const t = useTranslations("graph");
  const [x, setX] = useState<Exploration>({ root, open: [], all: [], back: false });
  const [mode, setMode] = useState<"diagram" | "list">(() =>
    typeof window !== "undefined" && window.matchMedia("(max-width: 640px)").matches ? "list" : "diagram",
  );
  const ready = ix.acts.has(actOf(root));
  const view = useMemo<PathView | null>(() => (ready ? explore(ix, x, ctx) : null), [ready, ix, x, ctx]);
  const moreCiters = useMemo(() => (ready ? hiddenCiters(ix, x, ctx) : 0), [ready, ix, x, ctx]);

  useEffect(() => load(actOf(root)), [root, load]);
  // Load the acts the path reaches, so each node knows whether it leads anywhere further.
  useEffect(() => {
    for (const n of view?.nodes ?? []) if (!ix.acts.has(actOf(n.id))) load(actOf(n.id));
  }, [view, ix.acts, load]);

  const actions = useMemo<PathActions>(
    () => ({
      toggle: (id) => setX((cur) => toggle(cur, id)),
      more: (id) => setX((cur) => ({ ...cur, all: [...cur.all, id] })),
      start: (id) => go(id),
    }),
    [],
  );

  const label = ix.labels.get(root) ?? "";
  if (failed.has(actOf(root)) || (ready && !label)) {
    return (
      <section aria-labelledby="labyrinth-start">
        <h2 id="labyrinth-start" ref={heading} tabIndex={-1} className="text-xl tracking-tight outline-none">
          {t("notFound")}
        </h2>
        <StartLink from={null} className="mc-link mt-3 inline-block text-[13px]">
          {t("allActs")}
        </StartLink>
      </section>
    );
  }

  return (
    <section aria-labelledby="labyrinth-start" className="space-y-4">
      <StartLink from={actOf(root)} className="mc-link text-[13px] text-text-secondary">
        {splitLabel(label).act || actOf(root)}
      </StartLink>
      <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
        <h2 id="labyrinth-start" ref={heading} tabIndex={-1} className="text-xl tracking-tight outline-none">
          {label ? (
            <DayLink href={`/akt/${root}`} className="hover:underline">
              {label}
            </DayLink>
          ) : (
            t("loading")
          )}
        </h2>
        <button
          type="button"
          aria-pressed={x.back}
          onClick={() => setX((cur) => ({ ...cur, back: !cur.back }))}
          className={`h-8 rounded-sm border px-3 text-[13px] ${x.back ? "border-text-primary bg-surface-muted" : "border-border hover:bg-surface-muted"}`}
        >
          {t("back")}
        </button>
        <SegmentedControl
          label={t("view")}
          value={mode}
          onChange={setMode}
          options={[
            { value: "diagram", label: t("diagram") },
            { value: "list", label: t("list") },
          ]}
        />
        <Legend />
      </div>
      {view && x.back && !view.steps.some((s) => s.back) ? <p className="text-[13px] text-text-secondary">{t("noCiters")}</p> : null}
      {!view ? (
        <p className="text-[13px] text-text-tertiary" aria-live="polite">
          {t("loading")}
        </p>
      ) : view.steps.length === 0 && !x.back ? (
        <p className="text-[14px] text-text-secondary">{t("none")}</p>
      ) : mode === "diagram" ? (
        <PathFlow view={view} root={root} highlight={finding} actions={actions} moreCiters={moreCiters} />
      ) : (
        <PathList view={view} root={root} actions={actions} highlight={finding} moreCiters={moreCiters} labels={ix.labels} />
      )}
    </section>
  );
}

/** Line samples: state by line style, never by hue. */
export function LineSample({ state }: { state: RefState }) {
  return (
    <svg width="28" height="8" aria-hidden="true" className="flex-none">
      <line x1="1" y1="4" x2="27" y2="4" className={`lb-line lb-line--${state}`} />
    </svg>
  );
}

function Legend() {
  const t = useTranslations("graph");
  return (
    <ul className="ml-auto flex flex-wrap items-center gap-x-4 gap-y-1 text-[12px] text-text-secondary">
      {(["ok", "defect", "signal"] as const).map((s) => (
        <li key={s} className="inline-flex items-center gap-1.5">
          <LineSample state={s} />
          {t(s)}
        </li>
      ))}
    </ul>
  );
}

// ---------------------------------------------------------------------------------------------
// The same path as a list (screen readers, phones, no WebGL needed anywhere)
// ---------------------------------------------------------------------------------------------

function PathList(p: { view: PathView; root: string; actions: PathActions; highlight?: string; moreCiters: number; labels: ReadonlyMap<string, string> }) {
  const { view, root, actions, highlight, moreCiters, labels } = p;
  const t = useTranslations("graph");
  const { out, into } = useMemo(() => asTree(view, root), [view, root]);
  const rootNode = view.nodes.find((n) => n.id === root)!;
  return (
    <div className="grid gap-8 md:grid-cols-[1fr_minmax(0,18rem)]">
      <div>
        <h3 className="text-[13px] font-medium text-text-tertiary">{t("leads")}</h3>
        <TreeList items={out} actions={actions} highlight={highlight} labels={labels} />
        {rootNode.hidden > 0 ? <MoreButton n={rootNode.hidden} onClick={() => actions.more(root)} /> : null}
      </div>
      {into.length > 0 || moreCiters > 0 ? (
        <div>
          <h3 className="text-[13px] font-medium text-text-tertiary">{t("citers")}</h3>
          <ul className="mt-2 space-y-1">
            {into.map((i) => (
              <li key={i.node.id} className="flex flex-wrap items-baseline gap-x-2">
                <StartLink from={i.node.id} className="hover:underline">
                  {i.node.label}
                </StartLink>
                {i.step.state !== "ok" ? <StateMark state={i.step.state} label={stateLabel(t, i.step)} /> : null}
              </li>
            ))}
          </ul>
          {moreCiters > 0 ? <MoreButton n={moreCiters} onClick={() => actions.more(`<${root}`)} /> : null}
        </div>
      ) : null}
    </div>
  );
}

function MoreButton({ n, onClick }: { n: number; onClick: () => void }) {
  const t = useTranslations("graph");
  return (
    <button type="button" onClick={onClick} aria-label={t("moreLabel", { n })} className="mc-link mt-2 text-[13px] text-text-secondary">
      {t("more", { n })}
    </button>
  );
}

function TreeList({ items, actions, highlight, labels }: { items: TreeItem[]; actions: PathActions; highlight?: string; labels: ReadonlyMap<string, string> }) {
  const t = useTranslations("graph");
  if (items.length === 0) return null;
  return (
    <ul className="mt-2 space-y-1 border-l border-border pl-4">
      {items.map((i) => {
        const n = i.node;
        const canOpen = (n.onward ?? 0) > 0 && !i.repeat;
        return (
          <li key={`${i.step.from}>${n.id}`}>
            <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5">
              {canOpen ? (
                <button
                  type="button"
                  aria-expanded={n.open}
                  aria-label={t(n.open ? "collapse" : "expand", { label: n.label })}
                  onClick={() => actions.toggle(n.id)}
                  className="flex size-6 items-center justify-center rounded-sm hover:bg-surface-muted"
                >
                  <ChevronRight className={`size-4 transition-transform ${n.open ? "rotate-90" : ""}`} aria-hidden="true" />
                </button>
              ) : (
                <span className="inline-flex size-6 items-center justify-center" aria-hidden="true">
                  <LineSample state={i.step.state} />
                </span>
              )}
              <DayLink href={`/akt/${n.id}`} className={`hover:underline ${i.step.finding === highlight && highlight ? "font-medium" : ""}`}>
                {n.label}
              </DayLink>
              {i.step.via ? <span className="text-[12px] text-text-tertiary">{t("via", { label: splitLabel(labels.get(i.step.via) ?? i.step.via).head })}</span> : null}
              {i.step.state !== "ok" ? (
                <>
                  <StateMark state={i.step.state} label={stateLabel(t, i.step)} />
                  {i.step.finding ? (
                    <DayLink href={`/nahodka/${i.step.finding}`} className="mc-link text-[12px] text-text-secondary">
                      {t("finding")}
                    </DayLink>
                  ) : null}
                </>
              ) : null}
            </div>
            {i.children.length > 0 ? <TreeList items={i.children} actions={actions} highlight={highlight} labels={labels} /> : null}
            {n.open && n.hidden > 0 && !i.repeat ? <MoreButton n={n.hidden} onClick={() => actions.more(n.id)} /> : null}
          </li>
        );
      })}
    </ul>
  );
}

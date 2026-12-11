// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { RAMP } from "@alethialabs/brand/ramp-srgb";
import type { Finding, Graph as GraphData, Unit } from "@murtvi/schema";
import { FA2_ITERATIONS, seedPosition, type Positions } from "@/lib/labyrinth-seed";
import { useTranslations } from "next-intl";
import { useTheme } from "next-themes";
import { useEffect, useMemo, useRef, useState } from "react";
import { formatDate } from "@/lib/format";
import { egoGraph, searchNodes } from "@/lib/labyrinth-view";
import { findingActiveAt, inSpan, type RefState } from "@/lib/legal/timeline";
import type { Lang } from "@/lib/trust";
import { DayLink, useDay } from "./day";
import { StateMark } from "./marks";

type FindingLite = Pick<Finding, "id" | "kind" | "tier" | "brokenSince" | "tgt">;

export interface LabyrinthProps {
  /** The neighbourhood of the findings (lib/labyrinth-view.ts), not the whole corpus graph. */
  graph: GraphData;
  /** Server-computed positions for `graph` (the overview); other views are laid out here. */
  positions?: Positions;
  findings: FindingLite[];
  targets: Record<string, Pick<Unit, "versions">>;
  /** Acts with pages: a node links to /akt/{node id} when its act is one of them. */
  acts: string[];
  lang: Lang;
}

interface EdgeView {
  source: string;
  target: string;
  state: RefState;
  finding?: string;
}

/** Edges live on `day`, each with its state recomputed for that day. */
export function edgesAt(props: { graph: GraphData; findings: FindingLite[]; targets: LabyrinthProps["targets"] }, day: string): EdgeView[] {
  const byId = new Map(props.findings.map((f) => [f.id, f]));
  return props.graph.edges
    .filter((e) => !e.live || inSpan(e.live, day))
    .map((e) => {
      const f = e.finding ? byId.get(e.finding) : undefined;
      const active = f ? findingActiveAt(f, e.live ? { live: e.live } : undefined, props.targets[`${f.tgt.act}/${f.tgt.slug}`], day) : false;
      const state: RefState = f && active ? (f.tier === "signal" ? "signal" : "defect") : "ok";
      return { source: e.source, target: e.target, state, finding: active ? f?.id : undefined };
    });
}

/** Breadth-first reach from `start` over `edges`: node → depth. */
export function reachFrom(start: string, edges: Pick<EdgeView, "source" | "target">[]): Map<string, number> {
  const adj = new Map<string, string[]>();
  for (const e of edges) adj.set(e.source, [...(adj.get(e.source) ?? []), e.target]);
  const depth = new Map([[start, 0]]);
  const queue = [start];
  while (queue.length) {
    const cur = queue.shift()!;
    for (const nx of adj.get(cur) ?? []) {
      if (!depth.has(nx)) {
        depth.set(nx, depth.get(cur)! + 1);
        queue.push(nx);
      }
    }
  }
  return depth;
}

/** Fully transparent, as sigma parses it. */
const CLEAR = "#00000000";
const MAX_NODES = 200;
const TABLE_PAGE = 50;

function palette(dark: boolean) {
  return dark
    ? { ink: RAMP.gray50, mid: RAMP.gray400, faint: RAMP.gray700, bg: RAMP.gray1050 }
    : { ink: RAMP.gray950, mid: RAMP.gray600, faint: RAMP.gray300, bg: RAMP.gray50 };
}

type SigmaLike = { kill(): void; refresh(): void; on(ev: string, cb: (p: { node: string }) => void): void };
type GraphLike = {
  hasNode(id: string): boolean;
  forEachEdge(cb: (key: string, attrs: Record<string, unknown>, source: string, target: string) => void): void;
  forEachNode(cb: (id: string, attrs: Record<string, unknown>) => void): void;
  mergeEdgeAttributes(key: string, attrs: Record<string, unknown>): void;
  mergeNodeAttributes(id: string, attrs: Record<string, unknown>): void;
};

export function Labyrinth(props: LabyrinthProps) {
  const { day } = useDay();
  const t = useTranslations("graph");
  const ts = useTranslations("status");
  const { resolvedTheme } = useTheme();
  const container = useRef<HTMLDivElement>(null);
  const sigma = useRef<{ renderer: SigmaLike; graph: GraphLike } | null>(null);
  const [focus, setFocus] = useState<string>("");
  const [full, setFull] = useState<GraphData | null>(null);
  const [loading, setLoading] = useState(false);
  const [query, setQuery] = useState("");
  const [webgl, setWebgl] = useState(true);
  // Bumped when an async build finishes, so the restyle effect runs on the new renderer.
  const [built, setBuilt] = useState(0);
  const [onlyFindings, setOnlyFindings] = useState(true);
  const [tableAll, setTableAll] = useState(false);
  const acts = useMemo(() => new Set(props.acts), [props.acts]);

  // The graph on screen: the findings' neighbourhood, or the focused provision's reach.
  const view = useMemo<GraphData>(() => {
    if (!focus) return props.graph;
    const source = full ?? props.graph;
    return egoGraph(source, focus, (e) => !e.live || inSpan(e.live, day), 3, MAX_NODES);
    // `day` is deliberately left out: the reach is taken on the day of focusing, and moving the
    // scrubber restyles that view instead of rebuilding it.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [focus, full, props.graph]);
  const edges = useMemo(() => edgesAt({ graph: view, findings: props.findings, targets: props.targets }, day), [view, props.findings, props.targets, day]);
  const reach = useMemo(() => (focus ? reachFrom(focus, edges) : null), [focus, edges]);
  const labels = useMemo(() => new Map(view.nodes.map((n) => [n.id, n.label])), [view.nodes]);
  const matches = useMemo(() => searchNodes(full ?? props.graph, query), [full, props.graph, query]);

  async function loadFull() {
    if (full || loading) return;
    setLoading(true);
    try {
      const res = await fetch("/api/v1/graph.json");
      if (res.ok) setFull((await res.json()) as GraphData);
    } finally {
      setLoading(false);
    }
  }

  function pick(value: string) {
    setQuery(value);
    const hit = (full ?? props.graph).nodes.find((n) => n.label === value);
    if (hit) setFocus(hit.id);
  }

  // Build and lay out once per view (a few hundred nodes at most).
  useEffect(() => {
    const el = container.current;
    if (!el) return;
    let killed = false;
    (async () => {
      // Let the page settle first: the WebGL renderer is not needed for first paint.
      await new Promise<void>((r) => ("requestIdleCallback" in window ? window.requestIdleCallback(() => r(), { timeout: 1500 }) : setTimeout(r, 200)));
      if (killed) return;
      const [{ default: Graph }, { default: Sigma, DEFAULT_STYLES }, rendering] = await Promise.all([
        import("graphology"),
        import("sigma"),
        import("sigma/rendering"),
      ]);
      if (killed) return;
      const c = palette(resolvedTheme === "dark");
      const g = new Graph({ type: "directed", multi: true });
      const actList = [...new Set(view.nodes.map((n) => n.act))];
      const given = view === props.graph ? props.positions : undefined;
      view.nodes.forEach((n, i) => {
        const [x, y] = given?.[n.id] ?? seedPosition(view.nodes, i, actList);
        g.addNode(n.id, { x, y, size: 3 + Math.sqrt(n.inDegree ?? 0) * 1.5, label: n.label, color: c.mid });
      });
      for (const e of view.edges) {
        if (!g.hasNode(e.source) || !g.hasNode(e.target)) continue;
        g.addDirectedEdge(e.source, e.target, { color: c.mid, plainColor: c.mid, dashColor: CLEAR, size: 1.2, dashSize: 1, gapSize: 0 });
      }
      if (!given) {
        const { default: fa2 } = await import("graphology-layout-forceatlas2");
        if (killed) return;
        fa2.assign(g, { iterations: FA2_ITERATIONS, settings: { ...fa2.inferSettings(g), gravity: 1.5, slowDown: 4, barnesHutOptimize: g.order > 300 } });
      }
      try {
        const renderer = new Sigma(g, el, {
          primitives: {
            edges: {
              paths: [rendering.pathLine(), rendering.pathLoop()],
              extremities: [rendering.extremityArrow()],
              variables: {
                plainColor: { type: "color", default: CLEAR },
                dashColor: { type: "color", default: CLEAR },
                dashSize: { type: "number", default: 1 },
                gapSize: { type: "number", default: 0 },
              },
              layers: [
                rendering.layerPlain({ color: { attribute: "plainColor" } }),
                rendering.layerDashed({
                  dashColor: { attribute: "dashColor" },
                  dashSize: { attribute: "dashSize", mode: "pixels" },
                  gapSize: { attribute: "gapSize", mode: "pixels" },
                  cap: "round",
                }),
              ],
              defaultHead: "arrow",
            },
          },
          styles: {
            nodes: { ...DEFAULT_STYLES.nodes, labelColor: c.ink, labelFont: "Geist, system-ui, sans-serif", labelSize: 12 },
          },
          // Labels only where there is room for them (sigma's own collision grid), not all at once.
          settings: { labelRenderedSizeThreshold: 6, labelDensity: 0.4, itemSizesReference: "screen", autoRescale: true, stagePadding: 40, gestureTarget: "page" },
        } as never) as unknown as SigmaLike;
        renderer.on("clickNode", ({ node }) => setFocus((f) => (f === node ? "" : node)));
        sigma.current = { renderer, graph: g as unknown as GraphLike };
        setWebgl(true);
        setBuilt((b) => b + 1);
      } catch {
        setWebgl(false);
      }
    })();
    return () => {
      killed = true;
      sigma.current?.renderer.kill();
      sigma.current = null;
    };
  }, [view, resolvedTheme, props.graph, props.positions]);

  // Day and focus only restyle what is already drawn.
  useEffect(() => {
    const s = sigma.current;
    if (!s) return;
    const c = palette(resolvedTheme === "dark");
    const state = new Map<string, EdgeView>();
    for (const e of edges) state.set(`${e.source}\u0000${e.target}`, e);
    s.graph.forEachEdge((key, _a, source, target) => {
      const e = state.get(`${source}\u0000${target}`);
      const dim = !e || (reach !== null && !(reach.has(source) && reach.has(target)));
      const st = e?.state ?? "ok";
      s.graph.mergeEdgeAttributes(key, {
        hidden: !e,
        plainColor: st === "ok" ? (dim ? c.faint : c.mid) : CLEAR,
        dashColor: st === "ok" ? CLEAR : dim ? c.faint : c.ink,
        size: st === "ok" ? 1.2 : 2,
        dashSize: st === "defect" ? 6 : st === "signal" ? 1.5 : 1,
        gapSize: st === "defect" ? 4 : st === "signal" ? 3.5 : 0,
      });
    });
    s.graph.forEachNode((id) => {
      const d = reach?.get(id);
      const dim = reach !== null && d === undefined;
      s.graph.mergeNodeAttributes(id, {
        color: dim ? c.faint : id === focus ? c.ink : c.mid,
        forceLabel: id === focus,
        zIndex: id === focus ? 2 : 0,
      });
    });
    s.renderer.refresh();
  }, [edges, reach, focus, resolvedTheme, view, built]);

  const rows = edges.filter((e) => (!onlyFindings || e.state !== "ok") && (!reach || (reach.has(e.source) && reach.has(e.target))));
  const visible = tableAll ? rows : rows.slice(0, TABLE_PAGE);
  const href = (id: string) => (acts.has(id.split("/")[0]!) ? `/akt/${id}` : null);
  const node = (id: string) => {
    const h = href(id);
    const l = labels.get(id) ?? id;
    return h ? <DayLink href={h} className="hover:underline">{l}</DayLink> : l;
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end gap-4">
        <label className="flex flex-col gap-1 text-[13px]">
          <span className="vx-eyebrow">{t("search")}</span>
          <input
            type="search"
            list="labyrinth-nodes"
            value={query}
            onFocus={loadFull}
            onChange={(e) => pick(e.target.value)}
            placeholder={t("searchPlaceholder")}
            aria-label={t("focusLabel")}
            className="h-9 w-80 rounded-sm border border-input bg-input-fill px-2 text-[13px]"
          />
          <datalist id="labyrinth-nodes">
            {matches.map((m) => (
              <option key={m.id} value={m.label} />
            ))}
          </datalist>
        </label>
        {focus ? (
          <button type="button" onClick={() => { setFocus(""); setQuery(""); }} className="mc-link h-9 text-[13px]">
            {t("back")}
          </button>
        ) : null}
        <div className="ml-auto flex flex-wrap gap-4">
          <StateMark state="ok" label={ts("ok")} />
          <StateMark state="defect" label={ts("defect")} />
          <StateMark state="signal" label={ts("signal")} />
        </div>
      </div>
      <p className="font-mono text-[12px] text-text-secondary" aria-live="polite">
        {loading
          ? t("searchLoading")
          : focus
            ? `${t("focused", { label: labels.get(focus) ?? focus, nodes: view.nodes.length })}${view.nodes.length >= MAX_NODES ? ` ${t("capped", { max: MAX_NODES })}` : ""}`
            : t("overview", { nodes: view.nodes.length, edges: edges.length })}
      </p>

      <div
        ref={container}
        role="img"
        aria-label={t("canvasLabel")}
        className="mc-panel h-[560px] w-full overflow-hidden"
        style={{ background: "var(--surface)" }}
      >
        {!webgl ? <p className="p-6 text-[13px] text-text-secondary">{t("noWebgl")}</p> : null}
      </div>

      <section aria-labelledby="graph-table">
        <div className="flex flex-wrap items-baseline justify-between gap-3">
          <h2 id="graph-table" className="text-xl tracking-tight">{t("table")}</h2>
          <label className="flex items-center gap-2 text-[13px] text-text-secondary">
            <input type="checkbox" checked={onlyFindings} onChange={(e) => setOnlyFindings(e.target.checked)} />
            {t("onlyFindings")}
          </label>
        </div>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full min-w-[640px] text-[14px]">
            <caption className="sr-only">
              {t("tableCaption")} ({formatDate(day, props.lang)})
            </caption>
            <thead>
              <tr className="border-b border-border text-left">
                <th scope="col" className="vx-eyebrow py-2 pr-3 font-medium">{t("from")}</th>
                <th scope="col" className="vx-eyebrow py-2 pr-3 font-medium">{t("to")}</th>
                <th scope="col" className="vx-eyebrow py-2 pr-3 font-medium">{t("status")}</th>
                <th scope="col" className="vx-eyebrow py-2 font-medium">{t("finding")}</th>
              </tr>
            </thead>
            <tbody>
              {visible.length === 0 ? (
                <tr>
                  <td colSpan={4} className="py-6 text-center text-[13px] text-text-secondary">
                    {onlyFindings && edges.length > 0 ? (
                      <button type="button" className="mc-link" onClick={() => setOnlyFindings(false)}>
                        {t("noFindingsInView", { n: edges.length })}
                      </button>
                    ) : (
                      t("noEdges")
                    )}
                  </td>
                </tr>
              ) : null}
              {visible.map((e, i) => (
                <tr key={`${e.source}-${e.target}-${i}`} className="border-b border-border-faint">
                  <td className="py-2 pr-3">{node(e.source)}</td>
                  <td className="py-2 pr-3">{node(e.target)}</td>
                  <td className="py-2 pr-3">
                    <StateMark state={e.state} label={ts(e.state)} />
                  </td>
                  <td className="py-2 font-mono text-[12px]">
                    {e.finding ? <DayLink href={`/nahodka/${e.finding}`} className="mc-link">{e.finding}</DayLink> : "–"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {!tableAll && rows.length > TABLE_PAGE ? (
          <button type="button" onClick={() => setTableAll(true)} className="mc-link mt-3 text-[13px]">
            {t("showAll", { n: rows.length })}
          </button>
        ) : null}
      </section>
    </div>
  );
}

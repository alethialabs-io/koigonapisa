// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { RAMP } from "@alethialabs/brand/ramp-srgb";
import type { Finding, Graph as GraphData, Unit } from "@murtvi/schema";
import { useTranslations } from "next-intl";
import { useTheme } from "next-themes";
import { useEffect, useMemo, useRef, useState } from "react";
import { formatDate } from "@/lib/format";
import { findingActiveAt, inSpan, type RefState } from "@/lib/legal/timeline";
import type { Lang } from "@/lib/trust";
import { DayLink, useDay } from "./day";
import { StateMark } from "./marks";

type FindingLite = Pick<Finding, "id" | "kind" | "tier" | "brokenSince" | "tgt">;

export interface LabyrinthProps {
  graph: GraphData;
  findings: FindingLite[];
  targets: Record<string, Pick<Unit, "versions">>;
  /** node id → page path (act/slug) */
  hrefs: Record<string, string>;
  lang: Lang;
}

interface EdgeView {
  source: string;
  target: string;
  state: RefState;
  finding?: string;
}

/** Edges live on `day`, each with its state recomputed for that day. */
export function edgesAt(props: Pick<LabyrinthProps, "graph" | "findings" | "targets">, day: string): EdgeView[] {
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
/** Fully transparent, as sigma parses it. */
const CLEAR = "#00000000";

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

function palette(dark: boolean) {
  return dark
    ? { ink: RAMP.gray50, mid: RAMP.gray400, faint: RAMP.gray700, bg: RAMP.gray1050 }
    : { ink: RAMP.gray950, mid: RAMP.gray600, faint: RAMP.gray300, bg: RAMP.gray50 };
}

export function Labyrinth(props: LabyrinthProps) {
  const { day } = useDay();
  const t = useTranslations("graph");
  const ts = useTranslations("status");
  const { resolvedTheme } = useTheme();
  const container = useRef<HTMLDivElement>(null);
  const [focus, setFocus] = useState<string>("");
  const [webgl, setWebgl] = useState(true);
  const edges = useMemo(() => edgesAt(props, day), [props, day]);
  const reach = useMemo(() => (focus ? reachFrom(focus, edges) : null), [focus, edges]);
  const labels = useMemo(() => new Map(props.graph.nodes.map((n) => [n.id, n.label])), [props.graph.nodes]);

  useEffect(() => {
    const el = container.current;
    if (!el) return;
    let killed = false;
    let renderer: { kill(): void } | undefined;
    (async () => {
      const [{ default: Graph }, { default: Sigma, DEFAULT_STYLES }, rendering, fa2] = await Promise.all([
        import("graphology"),
        import("sigma"),
        import("sigma/rendering"),
        import("graphology-layout-forceatlas2"),
      ]);
      if (killed) return;
      const c = palette(resolvedTheme === "dark");
      const g = new Graph({ type: "directed", multi: true });
      const acts = [...new Set(props.graph.nodes.map((n) => n.act))];
      props.graph.nodes.forEach((n, i) => {
        const sector = (acts.indexOf(n.act) / acts.length) * Math.PI * 2;
        const angle = sector + (i % 7) * 0.25;
        const r = 1 + (i % 3) * 0.4;
        const d = reach?.get(n.id);
        const dim = reach !== null && d === undefined;
        g.addNode(n.id, {
          x: Math.cos(angle) * r,
          y: Math.sin(angle) * r,
          size: 4 + Math.sqrt(n.inDegree ?? 0) * 2.5 + (n.id === focus ? 3 : 0),
          label: d !== undefined && d > 0 ? `${n.label} · ${d}` : n.label,
          color: dim ? c.faint : n.id === focus ? c.ink : c.mid,
        });
      });
      for (const e of edges) {
        if (!g.hasNode(e.source) || !g.hasNode(e.target)) continue;
        const dim = reach !== null && !(reach.has(e.source) && reach.has(e.target));
        g.addDirectedEdge(e.source, e.target, {
          color: dim ? c.faint : e.state === "ok" ? c.mid : c.ink,
          // Solid edges draw on the plain layer; dashed/dotted ones leave it transparent so their gaps stay open.
          plainColor: e.state === "ok" ? (dim ? c.faint : c.mid) : CLEAR,
          dashColor: e.state === "ok" ? CLEAR : dim ? c.faint : c.ink,
          size: e.state === "ok" ? 1.2 : 2,
          dashSize: e.state === "defect" ? 6 : e.state === "signal" ? 1.5 : 1,
          gapSize: e.state === "defect" ? 4 : e.state === "signal" ? 3.5 : 0,
        });
      }
      fa2.default.assign(g, { iterations: 120, settings: { ...fa2.default.inferSettings(g), gravity: 1.5, slowDown: 4 } });
      try {
        renderer = new Sigma(g, el, {
          primitives: {
            edges: {
              paths: [rendering.pathLine(), rendering.pathLoop()],
              extremities: [rendering.extremityArrow()],
              // Per-edge attributes reach a layer only when declared here.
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
            // A `nodes` block replaces sigma's defaults wholesale, so extend them.
            nodes: { ...DEFAULT_STYLES.nodes, labelColor: c.ink, labelFont: "Geist, system-ui, sans-serif", labelSize: 12, labelVisibility: "visible" },
          },
          settings: { labelRenderedSizeThreshold: 0, itemSizesReference: "screen", autoRescale: true, stagePadding: 40, gestureTarget: "page" },
        } as never);
        (renderer as unknown as { on: (ev: string, cb: (p: { node: string }) => void) => void }).on("clickNode", ({ node }) => setFocus((f) => (f === node ? "" : node)));
      } catch {
        setWebgl(false);
      }
    })();
    return () => {
      killed = true;
      renderer?.kill();
    };
  }, [props.graph.nodes, edges, reach, focus, resolvedTheme]);

  const rings = reach ? [...reach.entries()].sort((a, b) => a[1] - b[1]) : [];

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-end gap-4">
        <label className="flex flex-col gap-1 text-[13px]">
          <span className="vx-eyebrow">{t("focus")}</span>
          <select
            value={focus}
            onChange={(e) => setFocus(e.target.value)}
            aria-label={t("focusLabel")}
            className="h-9 min-w-64 rounded-sm border border-input bg-input-fill px-2 text-[13px]"
          >
            <option value="">{t("focusNone")}</option>
            {props.graph.nodes.map((n) => (
              <option key={n.id} value={n.id}>
                {n.label}
              </option>
            ))}
          </select>
        </label>
        {reach ? <p className="font-mono text-[12px] text-text-secondary">{t("reach", { count: reach.size - 1 })}</p> : null}
        <div className="ml-auto flex flex-wrap gap-4">
          <StateMark state="ok" label={ts("ok")} />
          <StateMark state="defect" label={ts("defect")} />
          <StateMark state="signal" label={ts("signal")} />
        </div>
      </div>

      <div
        ref={container}
        role="img"
        aria-label={t("canvasLabel")}
        className="mc-panel h-[520px] w-full overflow-hidden"
        style={{ background: "var(--surface)" }}
      >
        {!webgl ? <p className="p-6 text-[13px] text-text-secondary">{t("noWebgl")}</p> : null}
      </div>

      {rings.length > 1 ? (
        <ol className="flex flex-wrap gap-x-6 gap-y-1 font-mono text-[12px] text-text-secondary">
          {rings.map(([id, d]) => (
            <li key={id}>
              {d} · {labels.get(id)}
            </li>
          ))}
        </ol>
      ) : null}

      <section aria-labelledby="graph-table">
        <h2 id="graph-table" className="text-xl tracking-tight">
          {t("table")}
        </h2>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full min-w-[640px] text-[14px]">
            <caption className="sr-only">
              {t("tableCaption")} ({formatDate(day, props.lang)})
            </caption>
            <thead>
              <tr className="border-b border-border text-left">
                <th scope="col" className="vx-eyebrow py-2 font-medium">{t("from")}</th>
                <th scope="col" className="vx-eyebrow py-2 font-medium">{t("to")}</th>
                <th scope="col" className="vx-eyebrow py-2 font-medium">{t("status")}</th>
                <th scope="col" className="vx-eyebrow py-2 font-medium">{t("finding")}</th>
              </tr>
            </thead>
            <tbody>
              {edges
                .filter((e) => !reach || (reach.has(e.source) && reach.has(e.target)))
                .map((e, i) => (
                  <tr key={`${e.source}-${e.target}-${i}`} className="border-b border-border-faint">
                    <td className="py-2">
                      {props.hrefs[e.source] ? <DayLink href={props.hrefs[e.source]!} className="hover:underline">{labels.get(e.source)}</DayLink> : labels.get(e.source)}
                    </td>
                    <td className="py-2">
                      {props.hrefs[e.target] ? <DayLink href={props.hrefs[e.target]!} className="hover:underline">{labels.get(e.target)}</DayLink> : labels.get(e.target)}
                    </td>
                    <td className="py-2">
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
      </section>
    </div>
  );
}

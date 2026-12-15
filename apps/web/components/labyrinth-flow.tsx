// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import "@xyflow/react/dist/base.css";
import {
  BaseEdge,
  EdgeLabelRenderer,
  getBezierPath,
  Handle,
  MarkerType,
  Panel,
  Position,
  ReactFlow,
  ReactFlowProvider,
  useReactFlow,
  type Edge,
  type EdgeProps,
  type Node,
  type NodeProps,
} from "@xyflow/react";
import { ArrowUpRight, ChevronRight, Maximize, Minus, Plus } from "lucide-react";
import { useTranslations } from "next-intl";
import { createContext, useContext, useEffect, useMemo, useState } from "react";
import { layout, NODE_H, NODE_W, type Positions } from "@/lib/labyrinth-layout";
import { splitLabel, type PathNode, type PathView, type Step } from "@/lib/labyrinth-paths";
import { DayLink } from "./day";
import type { PathActions } from "./labyrinth";

type NodeData = { node: PathNode; root: boolean };
type EdgeData = { step: Step; highlight: boolean };
type PathNodeType = Node<NodeData, "path">;
type StepEdgeType = Edge<EdgeData, "step">;

const Actions = createContext<PathActions>({ toggle: () => {}, more: () => {}, start: () => {} });

const NODE_TYPES = { path: PathNodeView };
const EDGE_TYPES = { step: StepEdge };
const FIT = { padding: 0.12, maxZoom: 1, duration: 200 };
const QUIET = {
  "node.a11yDescription.default": "",
  "node.a11yDescription.keyboardDisabled": "",
  "edge.a11yDescription.default": "",
  "handle.ariaLabel": "",
};

/**
 * The path as a diagram: React Flow draws, ELK (layered, left to right) places. Read-only: no
 * dragging, selecting or connecting; the controls inside the nodes are ordinary buttons and links
 * in tab order. The list view shows the same steps.
 */
export function PathFlow(p: { view: PathView; root: string; highlight?: string; actions: PathActions; moreCiters: number }) {
  return (
    <ReactFlowProvider>
      <Actions.Provider value={p.actions}>
        <Flow {...p} />
      </Actions.Provider>
    </ReactFlowProvider>
  );
}

function Flow({ view, root, highlight, actions, moreCiters }: { view: PathView; root: string; highlight?: string; actions: PathActions; moreCiters: number }) {
  const t = useTranslations("graph");
  const rf = useReactFlow();
  const [laid, setLaid] = useState<{ view: PathView; pos: Positions } | null>(null);

  useEffect(() => {
    let stale = false;
    layout(view).then((pos) => {
      if (!stale) setLaid({ view, pos });
    });
    return () => {
      stale = true;
    };
  }, [view]);

  const nodes = useMemo<PathNodeType[]>(
    () =>
      (laid?.view.nodes ?? []).map((n) => ({
        id: n.id,
        type: "path",
        position: laid!.pos[n.id] ?? { x: 0, y: 0 },
        width: NODE_W,
        height: NODE_H,
        data: { node: n, root: n.id === root },
        draggable: false,
        selectable: false,
        connectable: false,
      })),
    [laid, root],
  );
  const edges = useMemo<StepEdgeType[]>(
    () =>
      (laid?.view.steps ?? []).map((s) => ({
        id: `${s.back ? "<" : ">"}${s.from}>${s.to}`,
        source: s.from,
        target: s.to,
        type: "step",
        data: { step: s, highlight: Boolean(highlight && s.finding === highlight) },
        markerEnd: { type: MarkerType.ArrowClosed, width: 14, height: 14, color: s.state === "ok" ? "var(--text-tertiary)" : "var(--text-primary)" },
        selectable: false,
        focusable: false,
      })),
    [laid, highlight],
  );

  // Each new layout is fitted into view; a big path is zoomed out, never in past 100 %.
  // React Flow syncs controlled nodes after this render; fit once they are in its store.
  useEffect(() => {
    if (!laid) return;
    const id = window.setTimeout(() => void rf.fitView(FIT), 60);
    return () => window.clearTimeout(id);
  }, [laid, rf]);

  const label = view.nodes.find((n) => n.id === root)?.label ?? root;
  return (
    <div role="group" aria-label={t("canvas", { label })} className="mc-panel lb-flow h-[min(62vh,600px)] w-full overflow-hidden">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={NODE_TYPES}
        edgeTypes={EDGE_TYPES}
        nodesDraggable={false}
        nodesConnectable={false}
        elementsSelectable={false}
        nodesFocusable={false}
        edgesFocusable={false}
        zoomOnScroll={false}
        zoomOnDoubleClick={false}
        panOnScroll={false}
        preventScrolling={false}
        minZoom={0.15}
        maxZoom={1.5}
        ariaLabelConfig={QUIET}
      >
        {moreCiters > 0 ? (
          <Panel position="top-left">
            <button type="button" onClick={() => actions.more(`<${root}`)} aria-label={t("moreLabel", { n: moreCiters })} className="lb-chip">
              {t("more", { n: moreCiters })}
            </button>
          </Panel>
        ) : null}
        <Panel position="bottom-left" className="flex gap-1">
          <button type="button" onClick={() => void rf.zoomIn()} aria-label={t("zoomIn")} title={t("zoomIn")} className="lb-tool">
            <Plus className="size-4" aria-hidden="true" />
          </button>
          <button type="button" onClick={() => void rf.zoomOut()} aria-label={t("zoomOut")} title={t("zoomOut")} className="lb-tool">
            <Minus className="size-4" aria-hidden="true" />
          </button>
          <button type="button" onClick={() => void rf.fitView(FIT)} aria-label={t("fit")} title={t("fit")} className="lb-tool">
            <Maximize className="size-4" aria-hidden="true" />
          </button>
        </Panel>
      </ReactFlow>
    </div>
  );
}

function PathNodeView({ data }: NodeProps<PathNodeType>) {
  const t = useTranslations("graph");
  const actions = useContext(Actions);
  const { node: n, root } = data;
  const { head, act } = splitLabel(n.label);
  const canOpen = !root && n.depth > 0 && (n.onward ?? 0) > 0;
  const citer = n.depth < 0;
  const frame = root ? "lb-node--root" : n.end ? `lb-node--${n.end}` : "";
  const body = (
    <>
      {n.end ? <span className={`mc-dot mc-dot--${n.end === "defect" ? "defect" : "signal"}`} aria-hidden="true" /> : null}
      <span className="min-w-0 flex-1 text-left leading-tight">
        <span className="block truncate text-[13px] font-medium text-text-primary">{head}</span>
        {act ? <span className="block truncate font-mono text-[11px] text-text-tertiary">{act}</span> : null}
      </span>
      {n.end ? <span className="sr-only">{t("end")}</span> : null}
      {canOpen ? <ChevronRight className={`size-4 flex-none text-text-secondary transition-transform ${n.open ? "rotate-180" : ""}`} aria-hidden="true" /> : null}
    </>
  );
  const inner = "flex h-full min-w-0 flex-1 items-center gap-2 pl-3 pr-1";
  return (
    <div className={`lb-node ${frame}`} style={{ width: NODE_W, height: NODE_H }} title={n.label}>
      <Handle type="target" position={Position.Left} isConnectable={false} className="lb-handle" />
      {canOpen ? (
        <button
          type="button"
          aria-expanded={n.open}
          aria-label={t(n.open ? "collapse" : "expand", { label: n.label })}
          onClick={() => actions.toggle(n.id)}
          className={`nodrag nopan ${inner} rounded-l-md hover:bg-surface-muted`}
        >
          {body}
        </button>
      ) : citer ? (
        <button type="button" aria-label={t("startHere", { label: n.label })} onClick={() => actions.start(n.id)} className={`nodrag nopan ${inner} rounded-l-md hover:bg-surface-muted`}>
          {body}
        </button>
      ) : (
        <div className={inner}>{body}</div>
      )}
      <DayLink href={`/akt/${n.id}`} aria-label={t("open", { label: n.label })} title={t("open", { label: n.label })} className="nodrag nopan flex h-full w-7 flex-none items-center justify-center rounded-r-md text-text-tertiary hover:bg-surface-muted hover:text-text-primary">
        <ArrowUpRight className="size-3.5" aria-hidden="true" />
      </DayLink>
      {n.hidden > 0 ? (
        <button type="button" onClick={() => actions.more(n.id)} aria-label={t("moreLabel", { n: n.hidden })} className="nodrag nopan lb-chip absolute -bottom-3 left-3">
          {t("more", { n: n.hidden })}
        </button>
      ) : null}
      <Handle type="source" position={Position.Right} isConnectable={false} className="lb-handle" />
    </div>
  );
}

function StepEdge({ id, sourceX, sourceY, targetX, targetY, sourcePosition, targetPosition, data, markerEnd }: EdgeProps<StepEdgeType>) {
  const t = useTranslations("graph");
  const [path] = getBezierPath({ sourceX, sourceY, sourcePosition, targetX, targetY, targetPosition });
  // The state sits at the arrow's end, by the provision it fails to reach, where fanned-out
  // edges are far apart.
  const x = targetX - 12;
  const y = targetY;
  const s = data!.step;
  const tier = s.state === "signal" ? t("signal") : t(s.tier === "proven" ? "proven" : "probable");
  return (
    <>
      <BaseEdge id={id} path={path} markerEnd={markerEnd} className={`lb-line lb-line--${s.state}${data!.highlight ? " lb-line--mark" : ""}`} />
      {s.state !== "ok" ? (
        <EdgeLabelRenderer>
          <div className="nodrag nopan absolute" style={{ transform: `translate(-100%, -50%) translate(${x}px, ${y}px)`, pointerEvents: "all" }}>
            {s.finding ? (
              <DayLink href={`/nahodka/${s.finding}`} className={`lb-chip ${data!.highlight ? "lb-chip--mark" : ""}`}>
                {tier}
              </DayLink>
            ) : (
              <span className="lb-chip">{tier}</span>
            )}
          </div>
        </EdgeLabelRenderer>
      ) : null}
    </>
  );
}

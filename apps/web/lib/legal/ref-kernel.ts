// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * What the Lean kernel established about one reference (`Reference.kernel`, written by
 * `murtvi certify`).
 *
 * Every reference whose cited unit lies in the corpus is judged on the export's day (asOf) in
 * a verdict list: a theorem `refs.map (fun r => check corpus r asOf) = [...]`, this reference
 * at `index`. Through `Murtvi.ok_of_map`, an "ok" entry means that, given the recorded facts,
 * no defect of the specification holds for it on that day. A reference whose cited act is not
 * in the corpus, or that cites an act as a whole, is judged by nothing: it is out of scope,
 * never "in order".
 *
 * Pure. Tested in tests/ref-kernel.test.ts.
 */

import type { Reference } from "@murtvi/schema";

export type RefKernelState =
  /** The kernel checked this reference's verdict on asOf. */
  | { kind: "checked"; verdict: string; theorem: string; index: number; asOf: string }
  /** Judged by nothing: the cited act is outside the corpus, or the act as a whole is cited. */
  | { kind: "out-of-scope"; scope: "outside" | "act" | "spent" }
  /** In scope, but no theorem was checked for it (or the export was not certified). */
  | { kind: "unchecked"; reason?: string };

/** The kernel's word on `ref`. Without a certified export, scope still follows from the target. */
export function refKernel(ref: Pick<Reference, "kernel" | "tgt">, asOf: string, corpus?: ReadonlySet<string>): RefKernelState {
  const k = ref.kernel;
  if (k?.scope) return { kind: "out-of-scope", scope: k.scope };
  if (k?.theorem && k.verdict && k.index !== undefined) return { kind: "checked", verdict: k.verdict, theorem: k.theorem, index: k.index, asOf };
  if (!ref.tgt.path.length) return { kind: "out-of-scope", scope: "act" };
  if (corpus && !corpus.has(ref.tgt.act)) return { kind: "out-of-scope", scope: "outside" };
  return { kind: "unchecked", reason: k?.unchecked };
}

/** The kernel proved the reference in order on `day`: only on the day it was judged. */
export function kernelOkOn(state: RefKernelState, day: string): state is Extract<RefKernelState, { kind: "checked" }> {
  return state.kind === "checked" && state.verdict === "ok" && state.asOf === day;
}

/** "Corpus.ZddsRefs0.v3000004096_23_0 [5]": the theorem and the reference's place in its list. */
export function theoremRef(state: Extract<RefKernelState, { kind: "checked" }>): string {
  return `${state.theorem} [${state.index}]`;
}

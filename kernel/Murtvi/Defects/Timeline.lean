/-
SPDX-FileCopyrightText: 2026 Borislav Borisov
SPDX-License-Identifier: Apache-2.0

Timelines: the verdict on every day, from finitely many evaluations.

A reference's verdict can only change on a breakpoint (`check_stable`). So the verdict at
day 0 and at each breakpoint determines the verdict on every day: `timeline_at` proves
that looking a day up in `timeline c r` returns exactly `check c r d`.

The fine checker uses this. A penalty decree cites provisions on the day of the violation.
For each cited unit, a generated theorem fixes its timeline as a literal table, and
`timeline_at` turns a table lookup into a kernel-checked verdict for any day.
-/
import Murtvi.Defects.Restrict

namespace Murtvi

abbrev Timeline := List (Nat × Verdict)

/-- The verdict at day 0 and at every breakpoint. -/
def timeline (c : Corpus) (r : Reference) : Timeline :=
  (0 :: c.breakpoints r).map fun b => (b, check c r b)

/-- Look a day up: the entry with the latest day not after `d`. -/
def Timeline.at (t : Timeline) (d : Nat) : Option Verdict :=
  match maxOpt ((t.map (·.1)).filter fun b => decide (b ≤ d)) with
  | none => none
  | some b => (t.find? fun e => decide (e.1 = b)).map (·.2)

/-- **Timelines are exact.** For every day, the table lookup is the verdict. -/
theorem timeline_at (c : Corpus) (r : Reference) (d : Nat) :
    (timeline c r).at d = some (check c r d) := by
  have hdays : (timeline c r).map (·.1) = 0 :: c.breakpoints r := by
    simp [timeline, List.map_map, Function.comp_def]
  obtain ⟨m, hm⟩ : ∃ m, maxOpt (((timeline c r).map (·.1)).filter fun b => decide (b ≤ d)) =
      some m := maxOpt_isSome (by rw [hdays]; simp)
  obtain ⟨hmem, hmax⟩ := maxOpt_spec hm
  rw [hdays] at hmem hmax
  simp only [List.mem_filter, decide_eq_true_eq] at hmem
  have hmd : m ≤ d := hmem.2
  have hin : (m, check c r m) ∈ timeline c r := by
    simp only [timeline, List.mem_map]
    exact ⟨m, hmem.1, rfl⟩
  obtain ⟨e, he⟩ : ∃ e, (timeline c r).find? (fun e => decide (e.1 = m)) = some e := by
    apply Option.isSome_iff_exists.mp
    rw [List.find?_isSome]
    exact ⟨_, hin, by simp⟩
  have he1 : e.1 = m := by simpa using List.find?_some he
  have he2 : e.2 = check c r e.1 := by
    have := List.mem_of_find?_eq_some he
    simp only [timeline, List.mem_map] at this
    obtain ⟨b, _, rfl⟩ := this
    rfl
  simp only [Timeline.at, hm, he, Option.map_some, Option.some.injEq]
  rw [he2, he1]
  apply check_stable c r hmd
  intro b hb ⟨hlt, hle⟩
  have := hmax b (by simp [List.mem_filter, hb, hle])
  omega

/-- Timelines restrict to the cited act's records, like verdicts and blame. -/
theorem timeline_parts {acts : List ActRecord} {parts : Parts} (h : PartsOk parts)
    (r : Reference) :
    timeline (Corpus.ofParts acts parts) r = timeline (Corpus.forAct acts parts r.tgt.act) r := by
  have hrec : ((Corpus.ofParts acts parts).records.filter fun v => decide (v.unit = r.tgt)) =
      ((Corpus.forAct acts parts r.tgt.act).records.filter fun v => decide (v.unit = r.tgt)) :=
    filter_flatMap_parts h _ fun v hv => by simp only [decide_eq_true_eq] at hv; rw [hv]
  have hbp : (Corpus.ofParts acts parts).breakpoints r =
      (Corpus.forAct acts parts r.tgt.act).breakpoints r := by
    simp only [Corpus.breakpoints, hrec]; rfl
  simp only [timeline, hbp, check_parts h]

/-- A probe: "is unit `u` in force?", asked by a text that is always in force. The fine
checker asks this of every unit a penalty decree cites. -/
def probe (u : UnitId) : Reference := ⟨u, u, .explicit, ⟨0, none⟩, none⟩

end Murtvi

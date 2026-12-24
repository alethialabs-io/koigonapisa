/-
SPDX-FileCopyrightText: 2026 Borislav Borisov
SPDX-License-Identifier: Apache-2.0

Blame: on which day did a reference first break?

A verdict can only change on a *breakpoint*: a day on which some relevant interval starts
or ends (`check_stable`). So scanning breakpoints suffices, and `firstBreak_spec` proves
the day found is the earliest: the reference was never broken on any day before it,
including all the days between breakpoints that were never examined. The pipeline maps
the day back to the ДВ issue whose record starts there.
-/
import Murtvi.Defects.Soundness

namespace Murtvi

/-- Every day on which some interval relevant to `r` starts or ends: the citing text's
life, the cited act's records and the cited unit's records. Nothing else can change the
verdict (`check_stable`), so blame never scans unrelated parts of the corpus. -/
def Corpus.breakpoints (c : Corpus) (r : Reference) : List Nat :=
  r.live.endpoints ++
    ((c.acts.filter fun a => decide (a.act = r.tgt.act)).flatMap fun a => a.span.endpoints) ++
    ((c.records.filter fun v => decide (v.unit = r.tgt)).flatMap fun v => v.span.endpoints)

theorem any_congr_mem {α : Type} {l : List α} {f g : α → Bool}
    (h : ∀ x ∈ l, f x = g x) : l.any f = l.any g := by
  induction l with
  | nil => rfl
  | cons x xs ih =>
    simp only [List.any_cons, h x (by simp), ih (fun y hy => h y (by simp [hy]))]

open Check in
/-- **Stability.** With no breakpoint in `(d₁, d₂]`, the verdict on `d₁` and `d₂` is the
same. -/
theorem check_stable (c : Corpus) (r : Reference) {d₁ d₂ : Nat} (hle : d₁ ≤ d₂)
    (hgap : ∀ b ∈ c.breakpoints r, ¬ (d₁ < b ∧ b ≤ d₂)) :
    check c r d₁ = check c r d₂ := by
  have hr : r.live.contains d₁ = r.live.contains d₂ :=
    Interval.contains_stable _ hle fun b hb =>
      hgap b (by simp only [Corpus.breakpoints, List.mem_append]; exact Or.inl (Or.inl hb))
  have ha : ∀ a ∈ c.acts, a.act = r.tgt.act → a.span.contains d₁ = a.span.contains d₂ :=
    fun a hmem hact => Interval.contains_stable _ hle fun b hb =>
      hgap b (by
        simp only [Corpus.breakpoints, List.mem_append, List.mem_flatMap, List.mem_filter,
          decide_eq_true_eq]
        exact Or.inl (Or.inr ⟨a, ⟨hmem, hact⟩, hb⟩))
  have hv : ∀ v ∈ c.records, v.unit = r.tgt → v.span.contains d₁ = v.span.contains d₂ :=
    fun v hmem hu => Interval.contains_stable _ hle fun b hb =>
      hgap b (by
        simp only [Corpus.breakpoints, List.mem_append, List.mem_flatMap, List.mem_filter,
          decide_eq_true_eq]
        exact Or.inr ⟨v, ⟨hmem, hu⟩, hb⟩)
  have e1 : ∀ s, actHas c r d₁ s = actHas c r d₂ s := fun s =>
    any_congr_mem fun a hmem => by
      by_cases h : a.act = r.tgt.act
      · rw [ha a hmem h]
      · simp [h]
  have e2 : ∀ s, unitHas c r d₁ s = unitHas c r d₂ s := fun s =>
    any_congr_mem fun v hmem => by
      by_cases h : v.unit = r.tgt
      · rw [hv v hmem h]
      · simp [h]
  have e3 : exists_ c r d₁ = exists_ c r d₂ :=
    any_congr_mem fun v hmem => by
      by_cases h : v.unit = r.tgt
      · rw [hv v hmem h]
      · simp [h]
  have e4 : intendedOk c r d₁ = intendedOk c r d₂ := by
    unfold intendedOk; split
    · rfl
    · exact any_congr_mem fun v hmem => by
        by_cases h : v.unit = r.tgt
        · rw [hv v hmem h]
        · simp [h]
  have inner : ∀ v : Record,
      (c.records.any fun w =>
        decide (w.unit = r.tgt) && w.span.contains d₁ && decide (w.status = .live) &&
          decide (v.lineage ≠ w.lineage)) =
      (c.records.any fun w =>
        decide (w.unit = r.tgt) && w.span.contains d₂ && decide (w.status = .live) &&
          decide (v.lineage ≠ w.lineage)) := fun v =>
    any_congr_mem fun w hw => by
      by_cases h : w.unit = r.tgt
      · rw [hv w hw h]
      · simp [h]
  have e5 : twoLive c r d₁ = twoLive c r d₂ := by
    unfold twoLive
    simp only [inner]
    exact any_congr_mem fun v hmem => by
      by_cases h : v.unit = r.tgt
      · rw [hv v hmem h]
      · simp [h]
  simp only [check, hr, e1, e2, e3, e4, e5]

/-! ### Minimum and maximum of a list of days, with their specifications -/

def minOpt : List Nat → Option Nat
  | [] => none
  | x :: xs => some (match minOpt xs with
    | none => x
    | some m => min x m)

def maxOpt : List Nat → Option Nat
  | [] => none
  | x :: xs => some (match maxOpt xs with
    | none => x
    | some m => max x m)

theorem minOpt_spec : ∀ {l : List Nat} {m : Nat},
    minOpt l = some m → m ∈ l ∧ ∀ x ∈ l, m ≤ x
  | [], _, h => by simp [minOpt] at h
  | x :: xs, m, h => by
    simp only [minOpt, Option.some.injEq] at h
    cases hxs : minOpt xs with
    | none =>
      rw [hxs] at h; subst h
      have : xs = [] := by cases xs <;> simp_all [minOpt]
      subst this; simp
    | some m' =>
      rw [hxs] at h; subst h
      obtain ⟨hmem, hle⟩ := minOpt_spec hxs
      refine ⟨?_, ?_⟩
      · by_cases hc : x ≤ m'
        · simp [Nat.min_eq_left hc]
        · simp [Nat.min_eq_right (by omega : m' ≤ x), hmem]
      · intro y hy
        simp only [List.mem_cons] at hy
        rcases hy with rfl | hy
        · exact Nat.min_le_left _ _
        · exact Nat.le_trans (Nat.min_le_right _ _) (hle y hy)

theorem maxOpt_spec : ∀ {l : List Nat} {m : Nat},
    maxOpt l = some m → m ∈ l ∧ ∀ x ∈ l, x ≤ m
  | [], _, h => by simp [maxOpt] at h
  | x :: xs, m, h => by
    simp only [maxOpt, Option.some.injEq] at h
    cases hxs : maxOpt xs with
    | none =>
      rw [hxs] at h; subst h
      have : xs = [] := by cases xs <;> simp_all [maxOpt]
      subst this; simp
    | some m' =>
      rw [hxs] at h; subst h
      obtain ⟨hmem, hle⟩ := maxOpt_spec hxs
      refine ⟨?_, ?_⟩
      · by_cases hc : m' ≤ x
        · simp [Nat.max_eq_left hc]
        · simp [Nat.max_eq_right (by omega : x ≤ m'), hmem]
      · intro y hy
        simp only [List.mem_cons] at hy
        rcases hy with rfl | hy
        · exact Nat.le_max_left _ _
        · exact Nat.le_trans (hle y hy) (Nat.le_max_right _ _)

theorem maxOpt_isSome : ∀ {l : List Nat}, l ≠ [] → ∃ m, maxOpt l = some m
  | [], h => absurd rfl h
  | _ :: _, _ => ⟨_, rfl⟩

theorem minOpt_isSome : ∀ {l : List Nat}, l ≠ [] → ∃ m, minOpt l = some m
  | [], h => absurd rfl h
  | _ :: _, _ => ⟨_, rfl⟩

/-! ### First break -/

def Verdict.isBroken : Verdict → Bool
  | .defect _ => true
  | _ => false

/-- Earliest day, at or after the citing text first took effect, on which `r` is defective. -/
def firstBreak (c : Corpus) (r : Reference) : Option Nat :=
  minOpt ((c.breakpoints r).filter fun b =>
    decide (r.live.start ≤ b) && (check c r b).isBroken)

/-- A day `d'` on which `r` is broken has a breakpoint `m ≤ d'` (at or after the citing
text's start) on which it is already broken in the same way. -/
theorem broken_at_breakpoint (c : Corpus) (r : Reference) {d' : Nat}
    (hs : r.live.start ≤ d') (hb : (check c r d').isBroken = true) :
    ∃ m ∈ c.breakpoints r, r.live.start ≤ m ∧ m ≤ d' ∧ (check c r m).isBroken = true := by
  let S := (c.breakpoints r).filter fun b => decide (b ≤ d')
  have hstart : r.live.start ∈ S := by
    simp only [S, List.mem_filter, decide_eq_true_eq]
    refine ⟨?_, hs⟩
    simp only [Corpus.breakpoints, List.mem_append]
    exact Or.inl (Or.inl (Interval.start_mem_endpoints _))
  obtain ⟨m, hm⟩ := maxOpt_isSome (List.ne_nil_of_mem hstart)
  obtain ⟨hmS, hmax⟩ := maxOpt_spec hm
  simp only [S, List.mem_filter, decide_eq_true_eq] at hmS
  obtain ⟨hmbp, hmle⟩ := hmS
  have hgap : ∀ b ∈ c.breakpoints r, ¬ (m < b ∧ b ≤ d') := by
    rintro b hb ⟨h1, h2⟩
    have : b ≤ m := hmax b (by simp only [S, List.mem_filter, decide_eq_true_eq]; exact ⟨hb, h2⟩)
    omega
  have hstab := check_stable c r hmle hgap
  refine ⟨m, hmbp, hmax _ hstart, hmle, ?_⟩
  rw [hstab]; exact hb

/-- **Blame is exact.** If `firstBreak` returns `d`, the reference is broken on `d`, `d` is
a breakpoint (so it corresponds to a recorded event), and on *every* earlier day since
the citing text took effect, the reference was not broken. -/
theorem firstBreak_spec {c : Corpus} {r : Reference} {d : Nat}
    (h : firstBreak c r = some d) :
    (check c r d).isBroken = true ∧ d ∈ c.breakpoints r ∧
    ∀ d', r.live.start ≤ d' → d' < d → (check c r d').isBroken = false := by
  obtain ⟨hmem, hmin⟩ := minOpt_spec h
  simp only [List.mem_filter, Bool.and_eq_true, decide_eq_true_eq] at hmem
  obtain ⟨hbp, _, hbr⟩ := hmem
  refine ⟨hbr, hbp, ?_⟩
  intro d' hs hlt
  cases hb : (check c r d').isBroken
  · rfl
  · exfalso
    obtain ⟨m, hmbp, hms, hmle, hmb⟩ := broken_at_breakpoint c r hs hb
    have : d ≤ m := hmin m (by
      simp only [List.mem_filter, Bool.and_eq_true, decide_eq_true_eq]
      exact ⟨hmbp, hms, hmb⟩)
    omega

/-- If `firstBreak` finds nothing, the reference was never broken on any day since the
citing text took effect. -/
theorem firstBreak_none {c : Corpus} {r : Reference} (h : firstBreak c r = none) :
    ∀ d', r.live.start ≤ d' → (check c r d').isBroken = false := by
  intro d' hs
  cases hb : (check c r d').isBroken
  · rfl
  · exfalso
    obtain ⟨m, hmbp, hms, _, hmb⟩ := broken_at_breakpoint c r hs hb
    have hne : ((c.breakpoints r).filter fun b =>
        decide (r.live.start ≤ b) && (check c r b).isBroken) ≠ [] :=
      List.ne_nil_of_mem (by
        simp only [List.mem_filter, Bool.and_eq_true, decide_eq_true_eq]
        exact ⟨hmbp, hms, hmb⟩)
    obtain ⟨x, hx⟩ := minOpt_isSome hne
    simp only [firstBreak] at h
    rw [hx] at h; cases h

end Murtvi

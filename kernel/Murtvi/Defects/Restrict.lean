/-
SPDX-FileCopyrightText: 2026 Borislav Borisov
SPDX-License-Identifier: Apache-2.0

Scaling: a verdict depends only on the cited act's records.

Generated corpora store unit records in per-act *parts*. `check_parts` and
`firstBreak_parts` prove that judging a reference against the whole corpus is the same as
judging it against the cited act's part alone. Each finding's ground proof then evaluates
one act, not the entire statute book, while the theorem is still stated about the whole
corpus.
-/
import Murtvi.Defects.Blame

namespace Murtvi

abbrev Parts := List (ActId × List Record)

/-- Every record in a part belongs to that part's act. Generated modules prove this once by
`decide`. -/
def PartsOk (parts : Parts) : Prop := ∀ p ∈ parts, ∀ v ∈ p.2, v.unit.act = p.1

instance (parts : Parts) : Decidable (PartsOk parts) := by
  unfold PartsOk; infer_instance

/-- `PartsOk` as a Bool, for large generated corpora: `List.all` reduces iteratively in the
kernel, where the generic decidability instance would recurse once per record. -/
def partsOkB (parts : Parts) : Bool :=
  parts.all fun p => p.2.all fun v => decide (v.unit.act = p.1)

theorem partsOk_of_partsOkB {parts : Parts} (h : partsOkB parts = true) : PartsOk parts := by
  intro p hp v hv
  simp only [partsOkB, List.all_eq_true, decide_eq_true_eq] at h
  exact h p hp v hv

/-- `Corpus.WF` as a Bool, for the same reason. -/
def wfB (c : Corpus) : Bool :=
  c.records.all fun v => c.acts.any fun a => decide (a.act = v.unit.act)

theorem wf_of_wfB {c : Corpus} (h : wfB c = true) : c.WF := by
  intro v hv
  simp only [wfB, List.all_eq_true, List.any_eq_true, decide_eq_true_eq] at h
  exact h v hv

def Corpus.ofParts (acts : List ActRecord) (parts : Parts) : Corpus :=
  ⟨acts, parts.flatMap (·.2)⟩

/-- The corpus restricted to one act's records (acts are kept whole: they are few). -/
def Corpus.forAct (acts : List ActRecord) (parts : Parts) (a : ActId) : Corpus :=
  ⟨acts, (parts.filter fun p => decide (p.1 = a)).flatMap (·.2)⟩

theorem mem_forAct_iff {acts : List ActRecord} {parts : Parts} (h : PartsOk parts)
    {v : Record} {a : ActId} (hv : v.unit.act = a) :
    v ∈ (Corpus.ofParts acts parts).records ↔ v ∈ (Corpus.forAct acts parts a).records := by
  simp only [Corpus.ofParts, Corpus.forAct, List.mem_flatMap, List.mem_filter,
    decide_eq_true_eq]
  constructor
  · rintro ⟨p, hp, hvp⟩
    exact ⟨p, ⟨hp, (h p hp v hvp) ▸ hv⟩, hvp⟩
  · rintro ⟨p, ⟨hp, _⟩, hvp⟩
    exact ⟨p, hp, hvp⟩

theorem any_eq_of_mem_iff {α : Type} {l₁ l₂ : List α} {f : α → Bool}
    (h : ∀ x, f x = true → (x ∈ l₁ ↔ x ∈ l₂)) : l₁.any f = l₂.any f := by
  rw [Bool.eq_iff_iff]
  simp only [List.any_eq_true]
  constructor
  · rintro ⟨x, hx, hf⟩; exact ⟨x, (h x hf).mp hx, hf⟩
  · rintro ⟨x, hx, hf⟩; exact ⟨x, (h x hf).mpr hx, hf⟩

open Check in
/-- **Restriction.** Judging `r` against the whole corpus equals judging it against the
cited act's records alone. -/
theorem check_parts {acts : List ActRecord} {parts : Parts} (h : PartsOk parts)
    (r : Reference) (d : Nat) :
    check (Corpus.ofParts acts parts) r d = check (Corpus.forAct acts parts r.tgt.act) r d := by
  have key : ∀ f : Record → Bool, (∀ v, f v = true → v.unit = r.tgt) →
      (Corpus.ofParts acts parts).records.any f =
        (Corpus.forAct acts parts r.tgt.act).records.any f :=
    fun f hf => any_eq_of_mem_iff fun v hv => mem_forAct_iff h (by rw [hf v hv])
  have e1 : known (Corpus.ofParts acts parts) r = known (Corpus.forAct acts parts r.tgt.act) r :=
    key _ fun v hv => by simpa using hv
  have e2 : ∀ s, unitHas (Corpus.ofParts acts parts) r d s =
      unitHas (Corpus.forAct acts parts r.tgt.act) r d s := fun s =>
    key _ fun v hv => by simp only [Bool.and_eq_true, decide_eq_true_eq] at hv; exact hv.1.1
  have e3 : exists_ (Corpus.ofParts acts parts) r d =
      exists_ (Corpus.forAct acts parts r.tgt.act) r d :=
    key _ fun v hv => by simp only [Bool.and_eq_true, decide_eq_true_eq] at hv; exact hv.1
  have e4 : intendedOk (Corpus.ofParts acts parts) r d =
      intendedOk (Corpus.forAct acts parts r.tgt.act) r d := by
    unfold intendedOk; split
    · rfl
    · exact key _ fun v hv => by
        simp only [Bool.and_eq_true, decide_eq_true_eq] at hv; exact hv.1.1
  have e5 : ∀ s, actHas (Corpus.ofParts acts parts) r d s =
      actHas (Corpus.forAct acts parts r.tgt.act) r d s := fun _ => rfl
  have e6 : covers (Corpus.ofParts acts parts) r = covers (Corpus.forAct acts parts r.tgt.act) r :=
    rfl
  have inner : ∀ v : Record,
      ((Corpus.ofParts acts parts).records.any fun w =>
        decide (w.unit = r.tgt) && w.span.contains d && decide (w.status = .live) &&
          decide (v.lineage ≠ w.lineage)) =
      ((Corpus.forAct acts parts r.tgt.act).records.any fun w =>
        decide (w.unit = r.tgt) && w.span.contains d && decide (w.status = .live) &&
          decide (v.lineage ≠ w.lineage)) := fun _ =>
    key _ fun w hw => by simp only [Bool.and_eq_true, decide_eq_true_eq] at hw; exact hw.1.1.1
  have e7 : twoLive (Corpus.ofParts acts parts) r d =
      twoLive (Corpus.forAct acts parts r.tgt.act) r d := by
    unfold twoLive
    simp only [inner]
    exact key _ fun v hv => by
      simp only [Bool.and_eq_true, decide_eq_true_eq] at hv; exact hv.1.1.1
  simp only [check, e1, e2, e3, e4, e5, e6, e7]

theorem filter_flatMap_parts {parts : Parts} (h : PartsOk parts) {a : ActId}
    (q : Record → Bool) (hq : ∀ v, q v = true → v.unit.act = a) :
    (parts.flatMap (·.2)).filter q =
      ((parts.filter fun p => decide (p.1 = a)).flatMap (·.2)).filter q := by
  induction parts with
  | nil => rfl
  | cons p ps ih =>
    have hps : PartsOk ps := fun p' hp' => h p' (List.mem_cons_of_mem _ hp')
    simp only [List.flatMap_cons, List.filter_append, List.filter_cons]
    by_cases hp : p.1 = a
    · simp only [hp, decide_true, ite_true, List.flatMap_cons, List.filter_append, ih hps]
    · have hnil : p.2.filter q = [] := by
        rw [List.filter_eq_nil_iff]
        intro v hv hqv
        exact hp ((h p List.mem_cons_self v hv).symm.trans (hq v hqv))
      simp only [hp, decide_false, hnil, List.nil_append, ih hps]
      rfl

/-- **Restriction for blame.** The first break computed on the whole corpus equals the
first break computed on the cited act's records alone. -/
theorem firstBreak_parts {acts : List ActRecord} {parts : Parts} (h : PartsOk parts)
    (r : Reference) :
    firstBreak (Corpus.ofParts acts parts) r =
      firstBreak (Corpus.forAct acts parts r.tgt.act) r := by
  have hrec : ((Corpus.ofParts acts parts).records.filter fun v => decide (v.unit = r.tgt)) =
      ((Corpus.forAct acts parts r.tgt.act).records.filter fun v => decide (v.unit = r.tgt)) :=
    filter_flatMap_parts h _ fun v hv => by simp only [decide_eq_true_eq] at hv; rw [hv]
  have hbp : (Corpus.ofParts acts parts).breakpoints r =
      (Corpus.forAct acts parts r.tgt.act).breakpoints r := by
    simp only [Corpus.breakpoints, hrec]; rfl
  simp only [firstBreak, hbp, check_parts h]

end Murtvi

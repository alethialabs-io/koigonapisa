/-
SPDX-FileCopyrightText: 2026 Borislav Borisov
SPDX-License-Identifier: Apache-2.0

`check` agrees with the declarative specification `Defect`, for every corpus, every
reference and every day. This is what dvns-law does not have: there, each finding is a
ground evaluation of an unspecified function; here, the function is proved to mean
exactly what the specification says, once, and each finding inherits that meaning.
-/
import Murtvi.Defects.Check

namespace Murtvi

/-- Well-formed corpus: every unit record belongs to an act the corpus covers.
Generated corpora prove this by `decide`. -/
def Corpus.WF (c : Corpus) : Prop := ∀ v ∈ c.records, c.Covers v.unit.act

instance (c : Corpus) : Decidable c.WF := by
  unfold Corpus.WF Corpus.Covers; infer_instance

open Check

theorem lineageOk_spec {r : Reference} {v : Record} (h : lineageOk r v = true) :
    ∀ l, r.intended = some l → v.lineage = l := by
  intro l hin
  simp only [lineageOk, hin, decide_eq_true_eq] at h
  exact h

theorem lineageOk_of {r : Reference} {v : Record} (h : ∀ l, r.intended = some l → v.lineage = l) :
    lineageOk r v = true := by
  unfold lineageOk
  split
  · rfl
  · next l hin => simpa using h l hin

/-- **Soundness.** Every defect `check` reports satisfies the specification. -/
theorem check_sound {c : Corpus} {r : Reference} {d : Nat} {k : DefectKind}
    (h : check c r d = .defect k) : Defect c r d k := by
  unfold check at h
  split at h
  · cases h
  next hlive =>
  have hl : r.live.contains d = true := by simpa using hlive
  split at h
  next hA =>
    injection h with h; subst h
    simp only [actHas, List.any_eq_true, Bool.and_eq_true, decide_eq_true_eq] at hA
    obtain ⟨a, ha, ⟨h1, h2⟩, h3⟩ := hA
    exact .actRepealed a hl ha h1 h2 h3
  split at h
  · cases h
  next hcov =>
  split at h
  next hk =>
    injection h with h; subst h
    refine .dangling hl ?_ ?_
    · simp only [covers, List.any_eq_true, decide_eq_true_eq, Bool.not_eq_false] at hcov
      exact hcov
    · intro v hv heq
      simp only [known, List.any_eq_false, decide_eq_true_eq] at hk
      exact hk v hv heq
  split at h
  next hR =>
    injection h with h; subst h
    simp only [unitHas, List.any_eq_true, Bool.and_eq_true, decide_eq_true_eq] at hR
    obtain ⟨v, hv, ⟨h1, h2⟩, h3, h4⟩ := hR
    exact .repealed v hl hv h1 h2 h3 (lineageOk_spec h4)
  split at h
  next hV =>
    injection h with h; subst h
    simp only [unitHas, List.any_eq_true, Bool.and_eq_true, decide_eq_true_eq] at hV
    obtain ⟨v, hv, ⟨h1, h2⟩, h3, h4⟩ := hV
    exact .voided v hl hv h1 h2 h3 (lineageOk_spec h4)
  split at h
  next hP =>
    injection h with h; subst h
    simp only [unitHas, List.any_eq_true, Bool.and_eq_true, decide_eq_true_eq] at hP
    obtain ⟨v, hv, ⟨h1, h2⟩, h3, h4⟩ := hP
    exact .pending v hl hv h1 h2 h3 (lineageOk_spec h4)
  split at h
  next hE =>
    injection h with h; subst h
    refine .absent hl ?_ ?_
    · rename_i hk _ _ _
      simp only [known, Bool.not_eq_false, List.any_eq_true, decide_eq_true_eq] at hk
      exact hk
    · intro v hv heq
      simp only [exists_, List.any_eq_false, Bool.and_eq_true, decide_eq_true_eq,
        not_and] at hE
      simpa using hE v hv heq
  next hEx =>
  split at h
  next hT =>
    injection h with h; subst h
    simp only [twoLive, List.any_eq_true, Bool.and_eq_true, decide_eq_true_eq] at hT
    obtain ⟨v, hv, ⟨⟨h1, h2⟩, h3⟩, w, hw, ⟨⟨h4, h5⟩, h6⟩, h7⟩ := hT
    exact .ambiguous v w hl hv hw h1 h4 h2 h5 h3 h6 h7
  split at h
  next hI =>
    injection h with h; subst h
    cases hin : r.intended with
    | none => simp [intendedOk, hin] at hI
    | some l =>
      simp only [intendedOk, hin] at hI
      refine .misdirected l hl hin ?_ ?_
      · simp only [exists_, Bool.not_eq_false, List.any_eq_true, Bool.and_eq_true,
          decide_eq_true_eq] at hEx
        exact hEx
      · intro v hv h1 h2
        simp only [meant, List.any_eq_false, Bool.and_eq_true, decide_eq_true_eq,
          not_and] at hI
        exact hI v hv ⟨h1, h2⟩
  · cases h

/-- What an `ok` verdict means, positively: the citing text is in force, and on that day
the cited unit has a record that is in force. -/
theorem check_ok {c : Corpus} {r : Reference} {d : Nat} (h : check c r d = .ok) :
    r.live.contains d = true ∧
    (∃ v ∈ c.records, v.unit = r.tgt ∧ v.span.contains d = true ∧ v.status = .live) ∧
    (∀ l, r.intended = some l →
      ∃ v ∈ c.records, v.unit = r.tgt ∧ v.span.contains d = true ∧ v.lineage = l) := by
  unfold check at h
  split at h; · cases h
  next hlive =>
  refine ⟨by simpa using hlive, ?_⟩
  split at h; · cases h
  split at h; · cases h
  split at h; · cases h
  split at h; · cases h
  next hR =>
  split at h; · cases h
  next hV =>
  split at h; · cases h
  next hP =>
  split at h; · cases h
  next hE =>
  split at h; · cases h
  split at h; · cases h
  next hI =>
  -- a record in force on `d` of the intended lineage (any record, without one)
  have hpick : ∃ v ∈ c.records, v.unit = r.tgt ∧ v.span.contains d = true ∧
      lineageOk r v = true := by
    cases hin : r.intended with
    | none =>
      simp only [exists_, Bool.not_eq_false, List.any_eq_true, Bool.and_eq_true,
        decide_eq_true_eq] at hE
      obtain ⟨v, hv, h1, h2⟩ := hE
      exact ⟨v, hv, h1, h2, by simp [lineageOk, hin]⟩
    | some l =>
      simp only [intendedOk, hin, Bool.not_eq_false, meant, List.any_eq_true,
        Bool.and_eq_true, decide_eq_true_eq] at hI
      obtain ⟨v, hv, ⟨h1, h2⟩, h3⟩ := hI
      exact ⟨v, hv, h1, h2, by simp [lineageOk, hin, h3]⟩
  refine ⟨?_, ?_⟩
  · obtain ⟨v, hv, h1, h2, h4⟩ := hpick
    refine ⟨v, hv, h1, h2, ?_⟩
    have nR : ¬ (v.status = .repealed ∧ lineageOk r v = true) := fun hc =>
      hR (by
        simp only [unitHas, List.any_eq_true, Bool.and_eq_true, decide_eq_true_eq]
        exact ⟨v, hv, ⟨h1, h2⟩, hc⟩)
    have nV : ¬ (v.status = .voided ∧ lineageOk r v = true) := fun hc =>
      hV (by
        simp only [unitHas, List.any_eq_true, Bool.and_eq_true, decide_eq_true_eq]
        exact ⟨v, hv, ⟨h1, h2⟩, hc⟩)
    have nP : ¬ (v.status = .pending ∧ lineageOk r v = true) := fun hc =>
      hP (by
        simp only [unitHas, List.any_eq_true, Bool.and_eq_true, decide_eq_true_eq]
        exact ⟨v, hv, ⟨h1, h2⟩, hc⟩)
    cases hs : v.status
    · rfl
    · exact absurd ⟨hs, h4⟩ nR
    · exact absurd ⟨hs, h4⟩ nV
    · exact absurd ⟨hs, h4⟩ nP
  · intro l hin
    simp only [intendedOk, hin, Bool.not_eq_false, meant, List.any_eq_true,
      Bool.and_eq_true, decide_eq_true_eq] at hI
    obtain ⟨v, hv, ⟨h1, h2⟩, h3⟩ := hI
    exact ⟨v, hv, h1, h2, h3⟩

/-- **Completeness.** On a well-formed corpus, whenever the specification says a reference
is defective, `check` reports a defect (possibly a more fundamental one). -/
theorem check_complete {c : Corpus} {r : Reference} {d : Nat} {k : DefectKind}
    (hwf : c.WF) (hD : Defect c r d k) : ∃ k', check c r d = .defect k' := by
  -- The three non-defect verdicts each contradict `hD`.
  have hlive : r.live.contains d = true := by cases hD <;> assumption
  have hcov : covers c r = true := by
    simp only [covers, List.any_eq_true, decide_eq_true_eq]
    cases hD with
    | actRepealed a _ ha h1 => exact ⟨a, ha, h1⟩
    | dangling _ hc => exact hc
    | repealed v _ hv h1 => exact h1 ▸ hwf v hv
    | voided v _ hv h1 => exact h1 ▸ hwf v hv
    | pending v _ hv h1 => exact h1 ▸ hwf v hv
    | absent _ hex =>
      obtain ⟨v, hv, h1⟩ := hex
      exact h1 ▸ hwf v hv
    | ambiguous v _ _ hv _ h1 => exact h1 ▸ hwf v hv
    | misdirected _ _ _ hex =>
      obtain ⟨v, hv, h1, _⟩ := hex
      exact h1 ▸ hwf v hv
  cases hc : check c r d with
  | defect k' => exact ⟨k', rfl⟩
  | inactive =>
    exfalso; unfold check at hc; simp [hlive] at hc
    repeat (first | split at hc | skip) <;> simp_all
  | outOfScope =>
    exfalso; unfold check at hc; simp [hlive, hcov] at hc
    repeat (first | split at hc | skip) <;> simp_all
  | ok =>
    exfalso
    obtain ⟨_, ⟨v, hv, h1, h2, h3⟩, hint⟩ := check_ok hc
    cases hD with
    | actRepealed a _ ha ha1 ha2 ha3 =>
      unfold check at hc
      have : actHas c r d .repealed = true := by
        simp only [actHas, List.any_eq_true, Bool.and_eq_true, decide_eq_true_eq]
        exact ⟨a, ha, ⟨ha1, ha2⟩, ha3⟩
      simp [hlive, this] at hc
    | dangling _ _ hnone => exact hnone v hv h1
    | repealed w _ hw hw1 hw2 hw3 hw4 =>
      unfold check at hc
      have : unitHas c r d .repealed = true := by
        simp only [unitHas, List.any_eq_true, Bool.and_eq_true, decide_eq_true_eq]
        exact ⟨w, hw, ⟨hw1, hw2⟩, hw3, lineageOk_of hw4⟩
      simp [hlive, this] at hc
      repeat (first | split at hc | skip) <;> simp_all
    | voided w _ hw hw1 hw2 hw3 hw4 =>
      unfold check at hc
      have : unitHas c r d .voided = true := by
        simp only [unitHas, List.any_eq_true, Bool.and_eq_true, decide_eq_true_eq]
        exact ⟨w, hw, ⟨hw1, hw2⟩, hw3, lineageOk_of hw4⟩
      simp [hlive, this] at hc
      repeat (first | split at hc | skip) <;> simp_all
    | pending w _ hw hw1 hw2 hw3 hw4 =>
      unfold check at hc
      have : unitHas c r d .pending = true := by
        simp only [unitHas, List.any_eq_true, Bool.and_eq_true, decide_eq_true_eq]
        exact ⟨w, hw, ⟨hw1, hw2⟩, hw3, lineageOk_of hw4⟩
      simp [hlive, this] at hc
      repeat (first | split at hc | skip) <;> simp_all
    | absent _ _ hall => simp [hall v hv h1] at h2
    | ambiguous u w _ hu hw hu1 hw1 hu2 hw2 hu3 hw3 hne =>
      unfold check at hc
      have : twoLive c r d = true := by
        simp only [twoLive, List.any_eq_true, Bool.and_eq_true, decide_eq_true_eq]
        exact ⟨u, hu, ⟨⟨hu1, hu2⟩, hu3⟩, w, hw, ⟨⟨hw1, hw2⟩, hw3⟩, hne⟩
      simp [hlive, this] at hc
      repeat (first | split at hc | skip) <;> simp_all
    | misdirected l _ hin _ hall =>
      obtain ⟨w, hw, hw1, hw2, hw3⟩ := hint l hin
      exact hall w hw hw1 hw2 hw3

/-- No reference is both `ok` and defective (on a well-formed corpus). -/
theorem ok_iff_no_defect {c : Corpus} {r : Reference} {d : Nat} (hwf : c.WF)
    (hl : r.live.contains d = true) (hcov : c.Covers r.tgt.act) :
    check c r d = .ok ↔ ∀ k, ¬ Defect c r d k := by
  constructor
  · intro hok k hD
    obtain ⟨k', hk'⟩ := check_complete hwf hD
    rw [hok] at hk'; cases hk'
  · intro hno
    cases hc : check c r d with
    | ok => rfl
    | defect k => exact absurd (check_sound hc) (hno k)
    | inactive =>
      exfalso; unfold check at hc; simp [hl] at hc
      repeat (first | split at hc | skip) <;> simp_all
    | outOfScope =>
      exfalso
      have : covers c r = true := by
        simp only [covers, List.any_eq_true, decide_eq_true_eq]; exact hcov
      unfold check at hc; simp [hl, this] at hc
      repeat (first | split at hc | skip) <;> simp_all

end Murtvi

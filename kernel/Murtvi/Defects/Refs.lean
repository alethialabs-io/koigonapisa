/-
SPDX-FileCopyrightText: 2026 Borislav Borisov
SPDX-License-Identifier: Apache-2.0

Every reference, judged: verdict lists.

Findings are proved one theorem each. The references judged *in order* are too many for
that, so a generated module states the verdicts of many references at once, as a list:

  `refs.map (fun r => check corpus r asOf) = [.ok, .ok, .inactive, …]`

All references of one list cite units with the same grouping key (`unitKey`), so the whole
list restricts to that one group at once (`map_check_member`, or `map_check_absent` when no
unit of the key has a record). `check_of_map` reads one reference's verdict back out of the
list; `ok_of_map` and `defect_of_map` turn it into a statement about the specification:
an `ok` entry means no defect of `Defect` holds for that reference on that day, and the
cited unit has a record in force.
-/
import Murtvi.Defects.Buckets

namespace Murtvi

/-- **Restriction, for a list.** References that all cite units of group `p` are judged
against that group alone. -/
theorem map_check_member {acts : List ActRecord} {parts : KParts Nat}
    (h : KParts.ok unitKey parts = true) (hs : ascending (parts.map (·.1)) = true)
    {p : Nat × List Record} (hp : p ∈ parts) {refs : List Reference}
    (hk : refs.all (fun r => unitKey r.tgt == p.1) = true) (d : Nat) :
    refs.map (fun r => check (Corpus.ofKParts acts parts) r d) =
      refs.map (fun r => check ⟨acts, p.2⟩ r d) := by
  induction refs with
  | nil => rfl
  | cons r rs ih =>
    simp only [List.all_cons, Bool.and_eq_true] at hk
    simp only [List.map_cons, ih hk.2, check_member h hs hp (beq_iff_eq.mp hk.1) d]

/-- **Restriction, for a list whose key has no group.** No record of the corpus is of a unit
these references cite. -/
theorem map_check_absent {acts : List ActRecord} {parts : KParts Nat}
    (h : KParts.ok unitKey parts = true) {refs : List Reference}
    (ha : refs.all (fun r => (parts.map (·.1)).contains (unitKey r.tgt) == false) = true)
    (d : Nat) :
    refs.map (fun r => check (Corpus.ofKParts acts parts) r d) =
      refs.map (fun r => check ⟨acts, []⟩ r d) := by
  induction refs with
  | nil => rfl
  | cons r rs ih =>
    simp only [List.all_cons, Bool.and_eq_true] at ha
    simp only [List.map_cons, ih ha.2, check_absent h (beq_iff_eq.mp ha.1) d]

/-- One entry of a verdict list is that reference's verdict. -/
theorem check_of_map {c : Corpus} {d : Nat} {refs : List Reference} {vs : List Verdict}
    (h : refs.map (fun r => check c r d) = vs) {i : Nat} {r : Reference}
    (hr : refs[i]? = some r) : vs[i]? = some (check c r d) := by
  subst h
  simp [hr]

theorem verdict_of_map {c : Corpus} {d : Nat} {refs : List Reference} {vs : List Verdict}
    (h : refs.map (fun r => check c r d) = vs) {i : Nat} {r : Reference} {v : Verdict}
    (hr : refs[i]? = some r) (hv : vs[i]? = some v) : check c r d = v := by
  have := check_of_map h hr
  rw [hv] at this
  exact (Option.some.inj this).symm

/-- **What "в ред" means.** On a well-formed corpus, an `ok` entry of a verdict list says
that no defect of the specification holds for that reference on that day, and that the
cited unit has a record in force on it (of the intended lineage, `check_ok`). -/
theorem ok_of_map {c : Corpus} {d : Nat} {refs : List Reference} {vs : List Verdict}
    (hwf : c.WF) (h : refs.map (fun r => check c r d) = vs) {i : Nat} {r : Reference}
    (hr : refs[i]? = some r) (hv : vs[i]? = some .ok) :
    (∀ k, ¬ Defect c r d k) ∧
      ∃ v ∈ c.records, v.unit = r.tgt ∧ v.span.contains d = true ∧ v.status = .live := by
  have hc := verdict_of_map h hr hv
  refine ⟨fun k hD => ?_, (check_ok hc).2.1⟩
  obtain ⟨k', hk'⟩ := check_complete hwf hD
  rw [hc] at hk'
  cases hk'

/-- A defect entry of a verdict list satisfies the specification (`check_sound`). -/
theorem defect_of_map {c : Corpus} {d : Nat} {refs : List Reference} {vs : List Verdict}
    (h : refs.map (fun r => check c r d) = vs) {i : Nat} {r : Reference} {k : DefectKind}
    (hr : refs[i]? = some r) (hv : vs[i]? = some (.defect k)) : Defect c r d k :=
  check_sound (verdict_of_map h hr hv)

end Murtvi

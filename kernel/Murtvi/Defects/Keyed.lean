/-
SPDX-FileCopyrightText: 2026 Borislav Borisov
SPDX-License-Identifier: Apache-2.0

Restriction by any grouping key.

`Restrict` groups records by act. Large acts need finer groups: here records are grouped
by any key `κ` of their unit (the generator uses act + top-level article), and judging a
reference against the whole corpus is proved equal to judging it against the group of its
cited unit's key. A proof then scans one article instead of a whole code.
-/
import Murtvi.Defects.Timeline

namespace Murtvi

variable {K : Type} [DecidableEq K]

abbrev KParts (K : Type) := List (K × List Record)

def KParts.ok (κ : UnitId → K) (parts : KParts K) : Bool :=
  parts.all fun p => p.2.all fun v => decide (κ v.unit = p.1)

def Corpus.ofKParts (acts : List ActRecord) (parts : KParts K) : Corpus :=
  ⟨acts, parts.flatMap (·.2)⟩

def Corpus.forKey (acts : List ActRecord) (parts : KParts K) (k : K) : Corpus :=
  ⟨acts, (parts.filter fun p => decide (p.1 = k)).flatMap (·.2)⟩

/-- The key of a unit: its act and its top-level segment (article, §, …). -/
def articleKey (u : UnitId) : ActId × Option Seg := (u.act, u.path.head?)

def Zone.idx : Zone → Nat
  | .dr => 0 | .pr => 1 | .zr => 2 | .pzr => 3 | .pdr => 4 | .dzr => 5

/-- A numeric code for a top-level segment. Collisions are harmless: they only make a
group larger, never change a verdict (`check_keyed` holds for every key function). -/
def Seg.code : Seg → Nat
  | .art n s sup => (n * 64 + s) * 8 + sup
  | .sec z n s sup => 50000000 + ((z.idx * 100000 + n) * 64 + s) * 8 + sup
  | _ => 0

/-- The generator's grouping key: act and top-level article or §, as one number, so the
kernel compares keys natively. -/
def unitKey (u : UnitId) : Nat := u.act * 1000000000 + (u.path.head?.map Seg.code).getD 0

theorem mem_forKey_iff {κ : UnitId → K} {acts : List ActRecord} {parts : KParts K}
    (h : KParts.ok κ parts = true) {v : Record} {k : K} (hv : κ v.unit = k) :
    v ∈ (Corpus.ofKParts acts parts).records ↔ v ∈ (Corpus.forKey acts parts k).records := by
  simp only [KParts.ok, List.all_eq_true, decide_eq_true_eq] at h
  simp only [Corpus.ofKParts, Corpus.forKey, List.mem_flatMap, List.mem_filter,
    decide_eq_true_eq]
  constructor
  · rintro ⟨p, hp, hvp⟩
    exact ⟨p, ⟨hp, (h p hp v hvp) ▸ hv⟩, hvp⟩
  · rintro ⟨p, ⟨hp, _⟩, hvp⟩
    exact ⟨p, hp, hvp⟩

open Check in
theorem check_keyed {κ : UnitId → K} {acts : List ActRecord} {parts : KParts K}
    (h : KParts.ok κ parts = true) (r : Reference) (d : Nat) :
    check (Corpus.ofKParts acts parts) r d = check (Corpus.forKey acts parts (κ r.tgt)) r d := by
  have key : ∀ f : Record → Bool, (∀ v, f v = true → v.unit = r.tgt) →
      (Corpus.ofKParts acts parts).records.any f =
        (Corpus.forKey acts parts (κ r.tgt)).records.any f :=
    fun f hf => any_eq_of_mem_iff fun v hv => mem_forKey_iff h (by rw [hf v hv])
  have e1 : known (Corpus.ofKParts acts parts) r = known (Corpus.forKey acts parts (κ r.tgt)) r :=
    key _ fun v hv => by simpa using hv
  have e2 : ∀ s, unitHas (Corpus.ofKParts acts parts) r d s =
      unitHas (Corpus.forKey acts parts (κ r.tgt)) r d s := fun s =>
    key _ fun v hv => by simp only [Bool.and_eq_true, decide_eq_true_eq] at hv; exact hv.1.1
  have e3 : exists_ (Corpus.ofKParts acts parts) r d =
      exists_ (Corpus.forKey acts parts (κ r.tgt)) r d :=
    key _ fun v hv => by simp only [Bool.and_eq_true, decide_eq_true_eq] at hv; exact hv.1
  have e4 : intendedOk (Corpus.ofKParts acts parts) r d =
      intendedOk (Corpus.forKey acts parts (κ r.tgt)) r d := by
    unfold intendedOk; split
    · rfl
    · exact key _ fun v hv => by
        simp only [Bool.and_eq_true, decide_eq_true_eq] at hv; exact hv.1.1
  have inner : ∀ v : Record,
      ((Corpus.ofKParts acts parts).records.any fun w =>
        decide (w.unit = r.tgt) && w.span.contains d && decide (w.status = .live) &&
          decide (v.lineage ≠ w.lineage)) =
      ((Corpus.forKey acts parts (κ r.tgt)).records.any fun w =>
        decide (w.unit = r.tgt) && w.span.contains d && decide (w.status = .live) &&
          decide (v.lineage ≠ w.lineage)) := fun _ =>
    key _ fun w hw => by simp only [Bool.and_eq_true, decide_eq_true_eq] at hw; exact hw.1.1.1
  have e5 : twoLive (Corpus.ofKParts acts parts) r d =
      twoLive (Corpus.forKey acts parts (κ r.tgt)) r d := by
    unfold twoLive
    simp only [inner]
    exact key _ fun v hv => by
      simp only [Bool.and_eq_true, decide_eq_true_eq] at hv; exact hv.1.1.1
  simp only [check, e1, e2, e3, e4, e5]; rfl

theorem filter_flatMap_kparts {κ : UnitId → K} {parts : KParts K}
    (h : KParts.ok κ parts = true) {k : K}
    (q : Record → Bool) (hq : ∀ v, q v = true → κ v.unit = k) :
    (parts.flatMap (·.2)).filter q =
      ((parts.filter fun p => decide (p.1 = k)).flatMap (·.2)).filter q := by
  induction parts with
  | nil => rfl
  | cons p ps ih =>
    simp only [KParts.ok, List.all_cons, Bool.and_eq_true] at h
    simp only [List.flatMap_cons, List.filter_append, List.filter_cons]
    by_cases hp : p.1 = k
    · simp only [hp, decide_true, ite_true, List.flatMap_cons, List.filter_append, ih h.2]
    · have hnil : p.2.filter q = [] := by
        rw [List.filter_eq_nil_iff]
        intro v hv hqv
        have := List.all_eq_true.mp h.1 v hv
        simp only [decide_eq_true_eq] at this
        exact hp (this.symm.trans (hq v hqv))
      simp only [hp, decide_false, hnil, List.nil_append, ih h.2]
      rfl

theorem breakpoints_keyed {κ : UnitId → K} {acts : List ActRecord} {parts : KParts K}
    (h : KParts.ok κ parts = true) (r : Reference) :
    (Corpus.ofKParts acts parts).breakpoints r =
      (Corpus.forKey acts parts (κ r.tgt)).breakpoints r := by
  have hrec : ((Corpus.ofKParts acts parts).records.filter fun v => decide (v.unit = r.tgt)) =
      ((Corpus.forKey acts parts (κ r.tgt)).records.filter fun v => decide (v.unit = r.tgt)) :=
    filter_flatMap_kparts h _ fun v hv => by simp only [decide_eq_true_eq] at hv; rw [hv]
  simp only [Corpus.breakpoints, hrec]; rfl

theorem firstBreak_keyed {κ : UnitId → K} {acts : List ActRecord} {parts : KParts K}
    (h : KParts.ok κ parts = true) (r : Reference) :
    firstBreak (Corpus.ofKParts acts parts) r =
      firstBreak (Corpus.forKey acts parts (κ r.tgt)) r := by
  simp only [firstBreak, breakpoints_keyed h, check_keyed h]

theorem timeline_keyed {κ : UnitId → K} {acts : List ActRecord} {parts : KParts K}
    (h : KParts.ok κ parts = true) (r : Reference) :
    timeline (Corpus.ofKParts acts parts) r =
      timeline (Corpus.forKey acts parts (κ r.tgt)) r := by
  simp only [timeline, breakpoints_keyed h, check_keyed h]

/-- Strictly increasing: checked once, linearly, by the kernel. -/
def ascending : List Nat → Bool
  | a :: b :: t => decide (a < b) && ascending (b :: t)
  | _ => true

theorem ascending_tail {a : Nat} {t : List Nat} (h : ascending (a :: t) = true) :
    ascending t = true := by
  cases t with
  | nil => rfl
  | cons b t => simp only [ascending, Bool.and_eq_true] at h; exact h.2

theorem ascending_lt : ∀ {a : Nat} {t : List Nat}, ascending (a :: t) = true → ∀ x ∈ t, a < x
  | _, [], _, _, hx => by simp at hx
  | a, b :: t, h, x, hx => by
    simp only [ascending, Bool.and_eq_true, decide_eq_true_eq] at h
    simp only [List.mem_cons] at hx
    rcases hx with rfl | hx
    · exact h.1
    · exact Nat.lt_trans h.1 (ascending_lt h.2 x hx)

/-- With ascending keys, the group of a member's key is exactly that member. -/
theorem forKey_member {acts : List ActRecord} :
    ∀ {parts : KParts Nat}, ascending (parts.map (·.1)) = true → ∀ {p}, p ∈ parts →
      Corpus.forKey acts parts p.1 = ⟨acts, p.2⟩
  | [], _, _, hp => by simp at hp
  | q :: qs, hs, p, hp => by
    rw [List.map_cons] at hs
    have hlt := ascending_lt hs
    have hs' := ascending_tail hs
    simp only [List.mem_cons] at hp
    rcases hp with rfl | hp
    · have hnil : (qs.filter fun x => decide (x.1 = p.1)) = [] := by
        rw [List.filter_eq_nil_iff]
        intro x hx hxe
        have := hlt x.1 (List.mem_map_of_mem hx)
        simp only [decide_eq_true_eq] at hxe
        omega
      simp [Corpus.forKey, hnil]
    · have hne : q.1 ≠ p.1 := Nat.ne_of_lt (hlt p.1 (List.mem_map_of_mem hp))
      have ih := forKey_member (acts := acts) hs' hp
      simp only [Corpus.forKey, List.filter_cons, hne, decide_false] at ih ⊢
      exact ih

/-- A key with no group: the restricted corpus has no records at all. -/
theorem forKey_absent {acts : List ActRecord} {parts : KParts Nat} {k : Nat}
    (h : (parts.map (·.1)).contains k = false) : Corpus.forKey acts parts k = ⟨acts, []⟩ := by
  have : (parts.filter fun p => decide (p.1 = k)) = [] := by
    rw [List.filter_eq_nil_iff]
    intro p hp hpk
    simp only [decide_eq_true_eq] at hpk
    have hm : k ∈ parts.map (·.1) := hpk ▸ List.mem_map_of_mem (f := (·.1)) hp
    have := List.contains_iff_mem.mpr hm
    simp_all
  simp [Corpus.forKey, this]

theorem check_absent {acts : List ActRecord} {parts : KParts Nat}
    (h : KParts.ok unitKey parts = true) {r : Reference}
    (ha : (parts.map (·.1)).contains (unitKey r.tgt) = false) (d : Nat) :
    check (Corpus.ofKParts acts parts) r d = check ⟨acts, []⟩ r d := by
  rw [check_keyed h, forKey_absent ha]

theorem firstBreak_absent {acts : List ActRecord} {parts : KParts Nat}
    (h : KParts.ok unitKey parts = true) {r : Reference}
    (ha : (parts.map (·.1)).contains (unitKey r.tgt) = false) :
    firstBreak (Corpus.ofKParts acts parts) r = firstBreak ⟨acts, []⟩ r := by
  rw [firstBreak_keyed h, forKey_absent ha]

/-- **Timeline of one unit, from its own group.** -/
theorem timeline_member {acts : List ActRecord} {parts : KParts Nat}
    (h : KParts.ok unitKey parts = true) (hs : ascending (parts.map (·.1)) = true)
    {p : Nat × List Record} (hp : p ∈ parts) {r : Reference} (hk : unitKey r.tgt = p.1) :
    timeline (Corpus.ofKParts acts parts) r = timeline ⟨acts, p.2⟩ r := by
  rw [timeline_keyed h, hk, forKey_member hs hp]

theorem check_member {acts : List ActRecord} {parts : KParts Nat}
    (h : KParts.ok unitKey parts = true) (hs : ascending (parts.map (·.1)) = true)
    {p : Nat × List Record} (hp : p ∈ parts) {r : Reference} (hk : unitKey r.tgt = p.1)
    (d : Nat) : check (Corpus.ofKParts acts parts) r d = check ⟨acts, p.2⟩ r d := by
  rw [check_keyed h, hk, forKey_member hs hp]

theorem firstBreak_member {acts : List ActRecord} {parts : KParts Nat}
    (h : KParts.ok unitKey parts = true) (hs : ascending (parts.map (·.1)) = true)
    {p : Nat × List Record} (hp : p ∈ parts) {r : Reference} (hk : unitKey r.tgt = p.1) :
    firstBreak (Corpus.ofKParts acts parts) r = firstBreak ⟨acts, p.2⟩ r := by
  rw [firstBreak_keyed h, hk, forKey_member hs hp]

omit [DecidableEq K] in
theorem wf_ofKParts {acts : List ActRecord} {parts : KParts K}
    (h : wfB (Corpus.ofKParts acts parts) = true) : (Corpus.ofKParts acts parts).WF :=
  wf_of_wfB h

end Murtvi

/-
SPDX-FileCopyrightText: 2026 Borislav Borisov
SPDX-License-Identifier: Apache-2.0

Scaling (#6): the group index, checked in pieces.

A generated corpus splits its group index (`KParts Nat`, see `Keyed`) into *buckets*: a run
of neighbouring articles of one act per module. Each bucket proves its own facts once
(`bucketOk`: every record sits under its group's key, the keys ascend, every record's act
is known), so a bucket whose records did not change keeps its module, and its proofs come
from the build cache. The whole index is the concatenation of the buckets. Its facts
follow from the buckets' facts and one cheap check of the seams between neighbouring
buckets (`seams`), without evaluating a single record again.
-/
import Murtvi.Defects.Keyed

namespace Murtvi

/-- Every record of the part belongs to a known act. -/
def actsKnown (acts : List ActRecord) (l : KParts Nat) : Bool :=
  l.all fun p => p.2.all fun v => acts.any fun a => decide (a.act = v.unit.act)

/-- What one bucket proves about itself, by `decide`. -/
def bucketOk (acts : List ActRecord) (l : KParts Nat) : Bool :=
  KParts.ok unitKey l && ascending (l.map (·.1)) && actsKnown acts l

/-- A bucket: a slice of the group index together with its own facts. -/
abbrev Bucket (acts : List ActRecord) := { l : KParts Nat // bucketOk acts l = true }

/-- Neighbouring key lists meet in order: each list's last key is below the next list's
first key. Every list after the first must be non-empty. -/
def seams : List (List Nat) → Bool
  | a :: (y :: b) :: t => (a.getLast?.all fun x => decide (x < y)) && seams ((y :: b) :: t)
  | _ :: [] :: _ => false
  | _ => true

theorem ascending_append : ∀ {l₁ l₂ : List Nat}, ascending l₁ = true → ascending l₂ = true →
    (∀ x ∈ l₁.getLast?, ∀ y ∈ l₂.head?, x < y) → ascending (l₁ ++ l₂) = true
  | [], _, _, h₂, _ => by simpa using h₂
  | [_], [], _, _, _ => rfl
  | [a], b :: t, _, h₂, h => by
    simp only [List.cons_append, List.nil_append, ascending, Bool.and_eq_true,
      decide_eq_true_eq]
    exact ⟨h a (by simp) b (by simp), h₂⟩
  | a :: b :: t, l₂, h₁, h₂, h => by
    simp only [ascending, Bool.and_eq_true, decide_eq_true_eq] at h₁
    have ih := ascending_append (l₁ := b :: t) h₁.2 h₂ (fun x hx y hy => by
      first
      | exact h x hx y hy
      | exact h x (by simpa using hx) y hy)
    simp only [List.cons_append, ascending, Bool.and_eq_true, decide_eq_true_eq] at ih ⊢
    exact ⟨h₁.1, ih⟩

theorem ascending_flatten : ∀ {ls : List (List Nat)}, (∀ l ∈ ls, ascending l = true) →
    seams ls = true → ascending ls.flatten = true
  | [], _, _ => rfl
  | [l], h, _ => by simpa using h l (by simp)
  | _ :: [] :: _, _, hs => by simp [seams] at hs
  | l₁ :: (y :: b) :: t, h, hs => by
    simp only [seams, Bool.and_eq_true] at hs
    have ih := ascending_flatten (ls := (y :: b) :: t)
      (fun l hl => h l (List.mem_cons_of_mem _ hl)) hs.2
    rw [List.flatten_cons]
    refine ascending_append (h l₁ List.mem_cons_self) ih ?_
    intro x hx y' hy'
    have h1 := hs.1
    rw [Option.mem_def] at hx hy'
    simp [hx] at h1
    simp [List.flatten_cons] at hy'
    omega

theorem kparts_ok_flatten {κ : UnitId → Nat} {ls : List (KParts Nat)}
    (h : ∀ l ∈ ls, KParts.ok κ l = true) : KParts.ok κ ls.flatten = true := by
  simp only [KParts.ok, List.all_eq_true] at h ⊢
  intro p hp
  obtain ⟨l, hl, hpl⟩ := List.mem_flatten.mp hp
  exact h l hl p hpl

theorem actsKnown_flatten {acts : List ActRecord} {ls : List (KParts Nat)}
    (h : ∀ l ∈ ls, actsKnown acts l = true) : actsKnown acts ls.flatten = true := by
  simp only [actsKnown, List.all_eq_true] at h ⊢
  intro p hp
  obtain ⟨l, hl, hpl⟩ := List.mem_flatten.mp hp
  exact h l hl p hpl

theorem wf_of_actsKnown {acts : List ActRecord} {parts : KParts Nat}
    (h : actsKnown acts parts = true) : (Corpus.ofKParts acts parts).WF := by
  apply wf_of_wfB
  simp only [wfB, actsKnown, Corpus.ofKParts, List.all_eq_true] at h ⊢
  intro v hv
  obtain ⟨p, hp, hvp⟩ := List.mem_flatMap.mp hv
  exact h p hp v hvp

/-- The whole index: the buckets, in order. -/
def Bucket.join {acts : List ActRecord} (bs : List (Bucket acts)) : KParts Nat :=
  (bs.map (·.1)).flatten

theorem Bucket.ok {acts : List ActRecord} (b : Bucket acts) :
    KParts.ok unitKey b.1 = true ∧ ascending (b.1.map (·.1)) = true ∧
      actsKnown acts b.1 = true := by
  have h := b.2
  simp only [bucketOk, Bool.and_eq_true] at h
  exact ⟨h.1.1, h.1.2, h.2⟩

theorem buckets_ok {acts : List ActRecord} (bs : List (Bucket acts)) :
    KParts.ok unitKey (Bucket.join bs) = true :=
  kparts_ok_flatten fun l hl => by
    obtain ⟨b, _, rfl⟩ := List.mem_map.mp hl
    exact (Bucket.ok b).1

theorem buckets_keys {acts : List ActRecord} :
    ∀ bs : List (Bucket acts),
      (Bucket.join bs).map (·.1) = (bs.map fun b => b.1.map (·.1)).flatten
  | [] => rfl
  | b :: t => by
    have ih := buckets_keys t
    simp only [Bucket.join, List.map_cons, List.flatten_cons, List.map_append] at ih ⊢
    rw [ih]

/-- The index's keys ascend: each bucket's do, and the seams hold (checked by `decide` on
the keys alone). -/
theorem buckets_asc {acts : List ActRecord} (bs : List (Bucket acts))
    (h : seams (bs.map fun b => b.1.map (·.1)) = true) :
    ascending ((Bucket.join bs).map (·.1)) = true := by
  rw [buckets_keys]
  refine ascending_flatten ?_ h
  intro l hl
  obtain ⟨b, _, rfl⟩ := List.mem_map.mp hl
  exact (Bucket.ok b).2.1

theorem buckets_wf {acts : List ActRecord} (bs : List (Bucket acts)) :
    (Corpus.ofKParts acts (Bucket.join bs)).WF :=
  wf_of_actsKnown (actsKnown_flatten fun l hl => by
    obtain ⟨b, _, rfl⟩ := List.mem_map.mp hl
    exact (Bucket.ok b).2.2)

/-- A group of a bucket is in the index. -/
theorem mem_join {acts : List ActRecord} {bs : List (Bucket acts)} {b : Bucket acts}
    (hb : b ∈ bs) {p : Nat × List Record} (hp : p ∈ b.1) : p ∈ Bucket.join bs :=
  List.mem_flatten.mpr ⟨b.1, List.mem_map.mpr ⟨b, hb, rfl⟩, hp⟩

end Murtvi

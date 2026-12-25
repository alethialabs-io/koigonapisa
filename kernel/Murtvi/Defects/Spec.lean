/-
SPDX-FileCopyrightText: 2026 Borislav Borisov
SPDX-License-Identifier: Apache-2.0

Declarative specification: when is a reference defective on a given day?

This file is meant to be read by lawyers (with the glossary in docs/METHODOLOGY.md).
It says nothing about *how* defects are found; `Murtvi.Defects.Check` does that, and
`Murtvi.Defects.Soundness` proves the two agree for every corpus, reference and day.
-/
import Murtvi.Core.Corpus

namespace Murtvi

inductive DefectKind where
  | actRepealed  -- the cited act as a whole is repealed
  | dangling     -- the cited unit never existed in the cited act
  | repealed     -- the cited unit is repealed
  | voided       -- the cited unit was declared unconstitutional
  | pending      -- the cited unit is promulgated but not yet in force
  | absent       -- the cited unit exists at other times, but not on this day
  | ambiguous    -- two units in force hold the cited number (a numbering clash in ДВ)
  | misdirected  -- the path resolves, but to different content than the legislator cited
  deriving DecidableEq, Repr

/-- The cited act is covered by the corpus (we never call a unit of an unknown act
"non-existent"). -/
def Corpus.Covers (c : Corpus) (a : ActId) : Prop :=
  ∃ ar ∈ c.acts, ar.act = a

/-- `Defect c r d k`: on day `d`, reference `r` is defective in way `k`.
Every constructor requires that the citing text is in force on `d`. A repealed, voided or
pending record counts only if it is of the unit the words meant (its intended lineage,
when the reference has one): a different unit that took the cited number makes the
reference misdirected instead (#114). -/
inductive Defect (c : Corpus) (r : Reference) (d : Nat) : DefectKind → Prop where
  | actRepealed (a : ActRecord) :
      r.live.contains d = true → a ∈ c.acts → a.act = r.tgt.act →
      a.span.contains d = true → a.status = .repealed →
      Defect c r d .actRepealed
  | dangling :
      r.live.contains d = true → c.Covers r.tgt.act →
      (∀ v ∈ c.records, v.unit ≠ r.tgt) →
      Defect c r d .dangling
  | repealed (v : Record) :
      r.live.contains d = true → v ∈ c.records → v.unit = r.tgt →
      v.span.contains d = true → v.status = .repealed →
      (∀ l, r.intended = some l → v.lineage = l) →
      Defect c r d .repealed
  | voided (v : Record) :
      r.live.contains d = true → v ∈ c.records → v.unit = r.tgt →
      v.span.contains d = true → v.status = .voided →
      (∀ l, r.intended = some l → v.lineage = l) →
      Defect c r d .voided
  | pending (v : Record) :
      r.live.contains d = true → v ∈ c.records → v.unit = r.tgt →
      v.span.contains d = true → v.status = .pending →
      (∀ l, r.intended = some l → v.lineage = l) →
      Defect c r d .pending
  | absent :
      r.live.contains d = true →
      (∃ v ∈ c.records, v.unit = r.tgt) →
      (∀ v ∈ c.records, v.unit = r.tgt → v.span.contains d = false) →
      Defect c r d .absent
  /-- Two laws gave the cited number to units of their own and both are in force: the
  citation does not say which it means (ДВ бр. 63/2025, § 98 creates a second т. 11 in
  ЗКФН чл. 30, ал. 1). -/
  | ambiguous (v w : Record) :
      r.live.contains d = true → v ∈ c.records → w ∈ c.records →
      v.unit = r.tgt → w.unit = r.tgt →
      v.span.contains d = true → w.span.contains d = true →
      v.status = .live → w.status = .live → v.lineage ≠ w.lineage →
      Defect c r d .ambiguous
  | misdirected (l : Nat) :
      r.live.contains d = true → r.intended = some l →
      (∃ v ∈ c.records, v.unit = r.tgt ∧ v.span.contains d = true) →
      (∀ v ∈ c.records, v.unit = r.tgt → v.span.contains d = true → v.lineage ≠ l) →
      Defect c r d .misdirected

/-- Finding kinds shown to readers. A defective *delegation* reference means the secondary
act has lost its statutory basis: an orphaned regulation. -/
inductive FindingKind where
  | defect (k : DefectKind)
  | orphanDelegation (k : DefectKind)
  deriving DecidableEq, Repr

def classify (r : Reference) (k : DefectKind) : FindingKind :=
  if r.kind = .delegation then .orphanDelegation k else .defect k

end Murtvi

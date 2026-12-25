/-
SPDX-FileCopyrightText: 2026 Borislav Borisov
SPDX-License-Identifier: Apache-2.0

The decision procedure. Computable, kernel-reducible, and proved equivalent to
`Murtvi.Defects.Spec` in `Murtvi.Defects.Soundness`.
-/
import Murtvi.Defects.Spec

namespace Murtvi

inductive Verdict where
  | inactive    -- the citing text is not in force on this day; nothing to judge
  | outOfScope  -- the cited act is not covered by the corpus
  | ok
  | defect (k : DefectKind)
  deriving DecidableEq, Repr

namespace Check

def actHas (c : Corpus) (r : Reference) (d : Nat) (s : AStatus) : Bool :=
  c.acts.any fun a => decide (a.act = r.tgt.act) && a.span.contains d && decide (a.status = s)

def covers (c : Corpus) (r : Reference) : Bool :=
  c.acts.any fun a => decide (a.act = r.tgt.act)

def known (c : Corpus) (r : Reference) : Bool :=
  c.records.any fun v => decide (v.unit = r.tgt)

/-- The record is of the unit the citing words meant: of the intended lineage, when the
reference has one (#114). -/
def lineageOk (r : Reference) (v : Record) : Bool :=
  match r.intended with
  | none => true
  | some l => decide (v.lineage = l)

/-- The cited unit has a record of status `s` on day `d`. Only records of the intended
lineage count: a repealed unit that took the cited unit's number is not the cited unit
(ЗСВ ПЗР § 8 → чл. 164, ал. 3, #114). -/
def unitHas (c : Corpus) (r : Reference) (d : Nat) (s : UStatus) : Bool :=
  c.records.any fun v =>
    decide (v.unit = r.tgt) && v.span.contains d && (decide (v.status = s) && lineageOk r v)

def exists_ (c : Corpus) (r : Reference) (d : Nat) : Bool :=
  c.records.any fun v => decide (v.unit = r.tgt) && v.span.contains d

def meant (c : Corpus) (r : Reference) (d : Nat) (l : Nat) : Bool :=
  c.records.any fun v => decide (v.unit = r.tgt) && v.span.contains d && decide (v.lineage = l)

/-- Two records in force on day `d` hold the cited number, of different lineages. -/
def twoLive (c : Corpus) (r : Reference) (d : Nat) : Bool :=
  c.records.any fun v =>
    decide (v.unit = r.tgt) && v.span.contains d && decide (v.status = .live) &&
      c.records.any fun w =>
        decide (w.unit = r.tgt) && w.span.contains d && decide (w.status = .live) &&
          decide (v.lineage ≠ w.lineage)

def intendedOk (c : Corpus) (r : Reference) (d : Nat) : Bool :=
  match r.intended with
  | none => true
  | some l => meant c r d l

end Check

open Check in
/-- Judge reference `r` on day `d`. When several defects hold at once, the most
fundamental is reported: act repealed › never existed › repealed › voided › pending ›
absent › ambiguous › misdirected. Completeness (`check_complete`) guarantees no defect is ever reported as `ok`. -/
def check (c : Corpus) (r : Reference) (d : Nat) : Verdict :=
  if r.live.contains d = false then .inactive
  else if actHas c r d .repealed then .defect .actRepealed
  else if covers c r = false then .outOfScope
  else if known c r = false then .defect .dangling
  else if unitHas c r d .repealed then .defect .repealed
  else if unitHas c r d .voided then .defect .voided
  else if unitHas c r d .pending then .defect .pending
  else if exists_ c r d = false then .defect .absent
  else if twoLive c r d then .defect .ambiguous
  else if intendedOk c r d = false then .defect .misdirected
  else .ok

end Murtvi

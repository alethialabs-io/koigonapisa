/-
SPDX-FileCopyrightText: 2026 Borislav Borisov
SPDX-License-Identifier: Apache-2.0

The corpus as the kernel sees it: dated status records for acts and units, and dated
references between units. Texts themselves live in `data/`; the kernel reasons only about
the facts a verdict depends on, each of which the pipeline anchors to an official source.
-/
import Murtvi.Core.Path
import Murtvi.Core.Time

namespace Murtvi

/-- Status of a unit during one record's span. -/
inductive UStatus where
  | live      -- in force
  | repealed  -- отменен
  | voided    -- обявен за противоконституционен (Конституционен съд)
  | pending   -- обнародван, но още невлязъл в сила
  deriving DecidableEq, Repr

/-- One period of a unit's life with a single status. A unit has a record for every
period of its existence; a day covered by no record is a day the unit did not exist. -/
structure Record where
  unit    : UnitId
  span    : Interval
  status  : UStatus
  /-- Content identity assigned by the consolidation engine. Amendments that rewrite a
  unit's text keep its lineage; renumbering („досегашната ал. 3 става ал. 4“) moves the
  lineage to the new path, and the old path gets the lineage of whatever takes its place. -/
  lineage : Nat
  deriving DecidableEq, Repr

inductive AStatus where
  | inForce
  | repealed
  | pending
  deriving DecidableEq, Repr

/-- One period of a whole act's life. Every act the corpus covers has at least one
`ActRecord`; an act with none is outside the corpus, never "non-existent". -/
structure ActRecord where
  act    : ActId
  span   : Interval
  status : AStatus
  deriving DecidableEq, Repr

inductive RefKind where
  | explicit    -- „по чл. 45, ал. 2 от ЗЗД“
  | self        -- „този закон“
  | definition  -- „по смисъла на § 1, т. 5 от ДР“
  | delegation  -- statutory basis of a secondary act
  | deadline    -- „в срок до …“
  deriving DecidableEq, Repr

/-- A reference from the text of `src` to `tgt`. `live` is when the citing text is in
force — a reference is only ever judged on days the citing words are law. -/
structure Reference where
  src  : UnitId
  tgt  : UnitId
  kind : RefKind
  live : Interval
  /-- Lineage of the unit at `tgt` when the citing words were enacted, if known: what
  the legislator meant. `none` disables the renumbering check for this reference. -/
  intended : Option Nat
  deriving DecidableEq, Repr

structure Corpus where
  acts    : List ActRecord
  records : List Record
  deriving Repr

end Murtvi

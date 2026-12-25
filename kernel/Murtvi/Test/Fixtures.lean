/-
SPDX-FileCopyrightText: 2026 Borislav Borisov
SPDX-License-Identifier: Apache-2.0

A worked, FICTIONAL example in the exact shape the pipeline generates for real acts:
facts, one theorem per finding closed by `decide`, and the general theorems applied to
turn each ground fact into a statement about the specification.

Acts (fictional): 1 = „Закон за примерните препратки“ (ЗПП),
                  2 = „Правилник за прилагане на ЗПП“ (ППЗПП).
-/
import Murtvi

namespace Murtvi.Test
open Murtvi Murtvi.Date

def zpp : ActId := 1
def ppzpp : ActId := 2

def chl7 : UnitId := ⟨zpp, [.art 7 0]⟩                       -- чл. 7 ЗПП
def chl12a_al3 : UnitId := ⟨zpp, [.art 12 1, .para 3 0]⟩     -- чл. 12а, ал. 3 ЗПП
def chl40 : UnitId := ⟨zpp, [.art 40 0]⟩                      -- чл. 40 ЗПП (never existed)
def ppChl1 : UnitId := ⟨ppzpp, [.art 1 0]⟩                    -- чл. 1 ППЗПП
def chl9_al3 : UnitId := ⟨zpp, [.art 9 0, .para 3 0]⟩         -- чл. 9, ал. 3 ЗПП
def chl9_al4 : UnitId := ⟨zpp, [.art 9 0, .para 4 0]⟩         -- чл. 9, ал. 4 ЗПП

def corpus : Corpus where
  acts := [
    ⟨zpp,   ⟨ymd 2001 1 1, none⟩, .inForce⟩,
    ⟨ppzpp, ⟨ymd 2002 1 1, none⟩, .inForce⟩ ]
  records := [
    ⟨chl7,       ⟨ymd 2001 1 1,  some (ymd 2020 3 1)⟩,  .live,     70⟩,
    ⟨chl7,       ⟨ymd 2020 3 1,  none⟩,                 .repealed, 70⟩,   -- „Отм.“, fictional ДВ
    ⟨chl12a_al3, ⟨ymd 2026 12 1, some (ymd 2028 1 1)⟩,  .pending, 121⟩,   -- в сила от 01.01.2028
    ⟨chl12a_al3, ⟨ymd 2028 1 1,  none⟩,                 .live,    121⟩,
    ⟨ppChl1,     ⟨ymd 2002 1 1,  none⟩,                 .live,    900⟩,
    -- 2023: „Създава се нова ал. 3. Досегашната ал. 3 става ал. 4.“ (fictional ДВ)
    ⟨chl9_al3,   ⟨ymd 2001 1 1,  some (ymd 2023 7 1)⟩,  .live,     93⟩,
    ⟨chl9_al3,   ⟨ymd 2023 7 1,  some (ymd 2025 1 1)⟩,  .live,     94⟩,   -- new content
    -- 2025: „Алинея 3 се отменя.“: the new ал. 3 goes, not the one the 2010 words meant
    ⟨chl9_al3,   ⟨ymd 2025 1 1,  none⟩,                 .repealed, 94⟩,
    ⟨chl9_al4,   ⟨ymd 2023 7 1,  none⟩,                 .live,     93⟩ ]  -- old ал. 3 moved here

theorem corpus_wf : corpus.WF := by decide

/-- чл. 1 ППЗПП names чл. 7 ЗПП as its statutory basis. -/
def basis : Reference := ⟨ppChl1, chl7, .delegation, ⟨ymd 2002 1 1, none⟩, some 70⟩
/-- A provision of ЗПП cites чл. 12а, ал. 3 — promulgated but deferred. -/
def toPending : Reference := ⟨⟨zpp, [.art 3 0]⟩, chl12a_al3, .explicit, ⟨ymd 2026 12 1, none⟩, some 121⟩
/-- A provision cites чл. 40, which never existed. -/
def toPhantom : Reference := ⟨⟨zpp, [.art 5 0]⟩, chl40, .explicit, ⟨ymd 2001 1 1, none⟩, none⟩
/-- A citation of another act the corpus does not cover: never reported as a defect. -/
def toOutside : Reference := ⟨⟨zpp, [.art 6 0]⟩, ⟨99, [.art 1 0]⟩, .explicit, ⟨ymd 2001 1 1, none⟩, none⟩
/-- A provision written in 2010 cites „чл. 9, ал. 3“, meaning the content now at ал. 4. -/
def toRenumbered : Reference :=
  ⟨⟨zpp, [.art 20 0]⟩, chl9_al3, .explicit, ⟨ymd 2010 1 1, none⟩, some 93⟩

def today : Nat := ymd 2026 12 10

-- Ground facts, checked by the kernel.
theorem basis_today   : check corpus basis today = .defect .repealed := by decide
theorem basis_2019    : check corpus basis (ymd 2019 6 1) = .ok := by decide
theorem basis_blame   : firstBreak corpus basis = some (ymd 2020 3 1) := by decide
theorem basis_orphan  : classify basis .repealed = .orphanDelegation .repealed := by decide
theorem pending_today : check corpus toPending today = .defect .pending := by decide
theorem pending_2028  : check corpus toPending (ymd 2028 1 1) = .ok := by decide
theorem phantom_today : check corpus toPhantom today = .defect .dangling := by decide
theorem outside_today : check corpus toOutside today = .outOfScope := by decide
theorem renum_2022    : check corpus toRenumbered (ymd 2022 1 1) = .ok := by decide
-- the repeal of the unit that took the cited number is not the cited unit's (#114)
theorem renum_today   : check corpus toRenumbered today = .defect .misdirected := by decide
theorem renum_blame   : firstBreak corpus toRenumbered = some (ymd 2023 7 1) := by decide

-- What the ground facts mean, via the general theorems.
example : Defect corpus basis today .repealed := check_sound basis_today
example : ∀ d, basis.live.start ≤ d → d < ymd 2020 3 1 →
    (check corpus basis d).isBroken = false :=
  (firstBreak_spec basis_blame).2.2
example : ∃ v ∈ corpus.records, v.unit = chl7 ∧ v.span.contains (ymd 2019 6 1) = true ∧
    v.status = .live :=
  (check_ok basis_2019).2.1
example : ∀ k, ¬ Defect corpus toPending (ymd 2028 1 1) k :=
  (ok_iff_no_defect corpus_wf (by decide) ⟨_, List.Mem.head _, rfl⟩).mp pending_2028

-- Many references at once, as the pipeline certifies the references judged in order: one
-- verdict list, and each entry read back as a statement about the specification.
def someRefs : List Reference := [basis, toRenumbered]
theorem someRefs_2022 :
    someRefs.map (fun r => check corpus r (ymd 2022 1 1)) = [.defect .repealed, .ok] := by
  decide
example : ∀ k, ¬ Defect corpus toRenumbered (ymd 2022 1 1) k :=
  (ok_of_map corpus_wf someRefs_2022 (i := 1) (r := toRenumbered) rfl rfl).1
example : Defect corpus basis (ymd 2022 1 1) .repealed :=
  defect_of_map someRefs_2022 (i := 0) (r := basis) rfl rfl

-- A numbering clash: in 2025 a second law creates „нова т. 11“ of чл. 30, ал. 1, where a
-- т. 11 has stood since 2016 and nothing is renumbered (as ДВ бр. 63/2025, § 98, ЗКФН).
def chl30_t11 : UnitId := ⟨zpp, [.art 30 0, .para 1 0, .item 11 0 0]⟩
def clash : Corpus where
  acts := [⟨zpp, ⟨ymd 2001 1 1, none⟩, .inForce⟩]
  records := [
    ⟨chl30_t11, ⟨ymd 2016 1 1, none⟩, .live, 300⟩,
    ⟨chl30_t11, ⟨ymd 2025 8 1, none⟩, .live, 301⟩ ]
/-- A provision of 2025 cites „т. 11“ of чл. 30, ал. 1. -/
def toClash : Reference :=
  ⟨⟨zpp, [.art 304 0, .para 5 0]⟩, chl30_t11, .explicit, ⟨ymd 2025 8 1, none⟩, some 301⟩
theorem clash_2024  : check clash { toClash with live := ⟨ymd 2024 1 1, none⟩, intended := none }
    (ymd 2024 6 1)
    = .ok := by decide
theorem clash_today : check clash toClash today = .defect .ambiguous := by decide
example : Defect clash toClash today .ambiguous := check_sound clash_today

end Murtvi.Test

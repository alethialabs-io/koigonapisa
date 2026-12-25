/-
SPDX-FileCopyrightText: 2026 Borislav Borisov
SPDX-License-Identifier: Apache-2.0

Structural addresses of Bulgarian normative units.

Unlike a `num*100 + suffix` encoding, a `Path` cannot collide: чл. 12а and чл. 1201 are
different values, and arbitrarily many letter suffixes and § zones are representable.
-/
namespace Murtvi

/-- Zone of a §-numbered supplementary provision. -/
inductive Zone where
  | dr   -- Допълнителни разпоредби
  | pr   -- Преходни разпоредби
  | zr   -- Заключителни разпоредби
  | pzr  -- Преходни и заключителни разпоредби
  | pdr  -- Преходни и допълнителни разпоредби
  | dzr  -- Допълнителни и заключителни разпоредби
  deriving DecidableEq, Repr

/-- One structural step. `s` is the Cyrillic letter suffix as a 1-based index in the
Bulgarian alphabet (а = 1, б = 2, …), `0` for none: чл. 12а = `.art 12 1`. `sup` is a
superscript on a stacked suffix: чл. 143я¹ = `.art 143 30 1`.
For `.letter c` (буква), `c` is the letter's index: б. „в“ = `.letter 3`. A подбуква sits
under its letter as `.letter c s`, `c` and `s` the indices of its two letters: подбуква
„бб“ = `.letter 2 2`, so б. „а“, подб. „бб“ = `[.letter 1, .letter 2 2]`.
An annex (приложение) is a top-level step after the act's provisions: Приложение № 1 =
`.annex 1`, a sole unnumbered Приложение `.annex 0`. Inside it a path nests fully
(`[.annex 0, .part 1, .section 0 2, .letter 23]`: Приложение, част I, раздел „Б“, б. „ц“; a
раздел designated by its letter alone has number 0). An annex that is a table has its columns
as `.col c` units under it, its numbered rows as точки (`.item n`, as ДВ names them: „т. 5“),
its rows without a number as `.row k` (k their place among such rows), and each cell under its
row: `[.annex 0, .item 5, .col 6]` is колона 6 of т. 5. -/
inductive Seg where
  | part     (n : Nat) (s : Nat := 0)                     -- Част (част четвърта „а“ = `.part 4 1`)
  | division (n : Nat) (s : Nat := 0)                     -- Дял
  | chapter  (n : Nat) (s : Nat := 0)                     -- Глава
  | section  (n : Nat) (s : Nat := 0)                     -- Раздел
  | art      (n : Nat) (s : Nat := 0) (sup : Nat := 0)    -- Член
  | para     (n : Nat) (s : Nat := 0) (sup : Nat := 0)    -- Алинея
  | item     (n : Nat) (s : Nat := 0) (sup : Nat := 0)    -- Точка
  | letter   (c : Nat) (s : Nat := 0)                     -- Буква (подбуква „бб“ = `.letter 2 2`)
  | sec      (z : Zone) (n : Nat) (s : Nat := 0) (sup : Nat := 0)  -- § in a supplementary zone
  | annex    (n : Nat) (s : Nat := 0)                     -- Приложение (№ n; 0: the sole one)
  | row      (n : Nat) (s : Nat := 0) (sup : Nat := 0)    -- ред of an annex's table, without a number
  | col      (n : Nat) (s : Nat := 0) (sup : Nat := 0)    -- колона of an annex's table (a cell, under a row)
  deriving DecidableEq, Repr

abbrev Path := List Seg

/-- Acts are numbered by the pipeline; the mapping to slugs (`zzd`, `dopk`, …) is emitted
next to every generated module. -/
abbrev ActId := Nat

/-- A unit of law: an act plus a path inside it. The empty path is the whole act. -/
structure UnitId where
  act  : ActId
  path : Path
  deriving DecidableEq, Repr

end Murtvi

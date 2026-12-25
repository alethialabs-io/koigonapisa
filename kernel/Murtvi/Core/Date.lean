/-
SPDX-FileCopyrightText: 2026 Borislav Borisov
SPDX-License-Identifier: Apache-2.0

Calendar dates as day numbers (days since 1879-01-01), computable in the kernel.
Proleptic Gregorian; algorithm after H. Hinnant, "chrono-compatible low-level date
algorithms" (`days_from_civil`), restricted to years ≥ 1 so it stays in `Nat`.
-/
namespace Murtvi.Date

/-- Days since 0000-03-01 for a civil date with `y ≥ 1`. -/
def civil (y m d : Nat) : Nat :=
  let y' := if m ≤ 2 then y - 1 else y
  let era := y' / 400
  let yoe := y' - era * 400
  let mp := if m > 2 then m - 3 else m + 9
  let doy := (153 * mp + 2) / 5 + d - 1
  let doe := yoe * 365 + yoe / 4 - yoe / 100 + doy
  era * 146097 + doe

/-- Day number of `y-m-d`, counted from 1879-01-01 = 0. -/
def ymd (y m d : Nat) : Nat := civil y m d - civil 1879 1 1

example : ymd 1879 1 1 = 0 := by decide
example : ymd 1879 1 2 = 1 := by decide
example : ymd 1880 1 1 = 365 := by decide
example : ymd 1881 1 1 = 731 := by decide        -- 1880 is a leap year
example : ymd 1900 3 1 - ymd 1900 2 28 = 1 := by decide   -- 1900 is not a leap year
example : ymd 2000 3 1 - ymd 2000 2 28 = 2 := by decide   -- 2000 is a leap year
example : ymd 2026 12 10 - ymd 1970 1 1 = 20797 := by decide   -- 2026-12-10 is Unix day 20797

end Murtvi.Date

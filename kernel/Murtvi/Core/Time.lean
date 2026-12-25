/-
SPDX-FileCopyrightText: 2026 Borislav Borisov
SPDX-License-Identifier: Apache-2.0

Days and half-open intervals.
-/
namespace Murtvi

-- Days are plain `Nat`: days since 1879-01-01 (the year of the first issue of Държавен
-- вестник). No alias, so arithmetic tactics (`omega`) apply unchanged.

/-- Half-open interval `[start, stop)`; `stop = none` is open-ended. -/
structure Interval where
  start : Nat
  stop  : Option Nat
  deriving DecidableEq, Repr

namespace Interval

def contains (i : Interval) (d : Nat) : Bool :=
  decide (i.start ≤ d) && (match i.stop with
    | none   => true
    | some e => decide (d < e))

/-- The days on which `contains` can change value. -/
def endpoints (i : Interval) : List Nat :=
  match i.stop with
  | none   => [i.start]
  | some e => [i.start, e]

theorem start_mem_endpoints (i : Interval) : i.start ∈ i.endpoints := by
  unfold endpoints; split <;> simp

theorem contains_iff (i : Interval) (d : Nat) :
    i.contains d = true ↔ i.start ≤ d ∧ ∀ e, i.stop = some e → d < e := by
  rcases i with ⟨s, _ | e⟩ <;> simp [contains]

/-- Between two days with no endpoint in `(d₁, d₂]`, membership cannot change. -/
theorem contains_stable (i : Interval) {d₁ d₂ : Nat} (hle : d₁ ≤ d₂)
    (hgap : ∀ b ∈ i.endpoints, ¬ (d₁ < b ∧ b ≤ d₂)) :
    i.contains d₁ = i.contains d₂ := by
  rw [Bool.eq_iff_iff, contains_iff, contains_iff]
  have hs := hgap i.start (start_mem_endpoints i)
  rcases i with ⟨s, _ | e⟩
  · simp at hs ⊢; omega
  · have he := hgap e (by simp [endpoints])
    simp at hs he ⊢; omega

end Interval
end Murtvi

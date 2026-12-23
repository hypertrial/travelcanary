import Lean

namespace Transition

/-- A normalized row contains its service-day side and observed suffix class.
    Codes 0 and 1 denote April 21 and 22; suffix codes 0 and 1 denote AS and HA. -/
structure Row where
  day : Nat
  suffix : Nat

def valid (r : Row) : Bool :=
  (r.day == 0 && r.suffix == 0) || (r.day == 1 && r.suffix == 1)

def certified (rows : List Row) : Bool :=
  rows.all valid && rows.any (fun r => r.day == 0) && rows.any (fun r => r.day == 1)

theorem universal (rows : List Row) (h : certified rows = true) :
    ∀ r ∈ rows, valid r = true := by
  simp only [certified, Bool.and_eq_true] at h
  exact List.all_eq_true.mp h.1.1

theorem nonempty_days (rows : List Row) (h : certified rows = true) :
    (∃ r ∈ rows, r.day = 0) ∧ (∃ r ∈ rows, r.day = 1) := by
  simp only [certified, Bool.and_eq_true, List.any_eq_true, beq_iff_eq] at h
  exact ⟨h.1.2, h.2⟩

end Transition

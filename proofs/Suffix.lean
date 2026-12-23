import Lean

namespace Suffix

/-- Airborne interval, with a marker for records changed by the scenario. -/
structure Interval where
  start : Int
  finish : Int
  changed : Bool

/-- The same strict two-minute overlap predicate used by the pair query. -/
def conflict (a b : Interval) : Prop :=
  a.finish > b.start + 2 ∧ b.finish > a.start + 2

/-- At each step, the supplied bounds cover all preceding finishes and the
preceding changed finishes respectively. Bounds may be any integers initially. -/
def scan : Int → Int → List Interval → Prop
  | _, _, [] => True
  | allMax, changedMax, x :: xs =>
      (if x.changed then allMax ≤ x.start + 2 else changedMax ≤ x.start + 2) ∧
      scan (max allMax x.finish)
        (if x.changed then max changedMax x.finish else changedMax) xs

/-- Every checked item respects the initial bound applicable to its marker. -/
theorem scan_bounds (xs : List Interval) (allMax changedMax : Int)
    (h : scan allMax changedMax xs) (x : Interval) (hx : x ∈ xs) :
    (if x.changed then allMax ≤ x.start + 2 else changedMax ≤ x.start + 2) := by
  induction xs generalizing allMax changedMax with
  | nil => simp at hx
  | cons y ys ih =>
    simp only [scan] at h
    simp only [List.mem_cons] at hx
    rcases hx with rfl | hx
    · exact h.1
    · have hbound := ih _ _ h.2 hx
      cases hc : x.changed <;> cases hy : y.changed <;>
        simp [hc, hy] at hbound ⊢ <;> omega

/-- The scan excludes every conflict between distinct list positions whenever
at least one of the two records changed. No ordering assumption is required. -/
theorem sound (xs : List Interval) (allMax changedMax : Int)
    (h : scan allMax changedMax xs) :
    xs.Pairwise (fun a b => (a.changed = true ∨ b.changed = true) → ¬ conflict a b) := by
  induction xs generalizing allMax changedMax with
  | nil => simp
  | cons x xs ih =>
    simp only [scan] at h
    apply List.pairwise_cons.mpr
    constructor
    · intro y hy changed both
      have hb := scan_bounds xs (max allMax x.finish)
        (if x.changed then max changedMax x.finish else changedMax) h.2 y hy
      cases hx : x.changed <;> cases hy' : y.changed <;>
        simp [hx, hy'] at changed hb <;> simp [conflict] at both <;> omega
    · exact ih _ _ h.2

end Suffix

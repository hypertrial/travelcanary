import Suffix

namespace Suffix

/-- Decreasing the interval and preserving its change flag is safe. -/
def covers (a x : Interval) : Prop :=
  a.start ≤ x.start ∧ x.finish ≤ a.finish ∧ a.changed = x.changed

theorem shrink {a b x y : Interval} (ax : covers a x) (by' : covers b y)
    (safe : (a.changed = true ∨ b.changed = true) → ¬ conflict a b) :
    (x.changed = true ∨ y.changed = true) → ¬ conflict x y := by
  intro changed h
  apply safe (by rw [ax.2.2, by'.2.2]; exact changed)
  unfold covers at ax by'
  unfold conflict at *
  omega

/-- A compressed position can cover several records only when all are
unchanged. For records in separate positions apply the pairwise scan. -/
theorem expandPair (xs : List Interval) (allMax changedMax : Int)
    (verified : scan allMax changedMax xs)
    (i j : Nat) (hi : i < xs.length) (hj : j < xs.length)
    (x y : Interval) (hx : covers xs[i] x) (hy : covers xs[j] y)
    (separate : i = j → x.changed = false ∧ y.changed = false)
    (changed : x.changed = true ∨ y.changed = true) : ¬ conflict x y := by
  have pairwise := List.pairwise_iff_getElem.mp (sound xs allMax changedMax verified)
  by_cases h : i = j
  · have := separate h
    simp [this.1, this.2] at changed
  by_cases lt : i < j
  · exact shrink hx hy (pairwise i j hi hj lt) changed
  · intro bad
    exact shrink hy hx (pairwise j i hj hi (by omega)) changed.symm ⟨bad.2,bad.1⟩

end Suffix
#print axioms Suffix.expandPair

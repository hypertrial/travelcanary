import Lean

namespace Tracking

/-- Inputs use nanodegrees and microseconds. The assumed latitude lower bound is
110000 metres per degree; the assumed speed limit is 350 metres per second. -/
def separated (latA latB timeA timeB : Int) : Prop :=
  (timeA - timeB).natAbs ≤ 60000000 ∧
  350 * (timeA - timeB).natAbs < 110 * (latA - latB).natAbs

instance (a b c d : Int) : Decidable (separated a b c d) := by
  unfold separated
  infer_instance

/-- If the lower bound on distance exceeds the maximum distance allowed by the
speed model, the observations cannot be from the same moving aircraft. The
caller must establish the physical lower bound and speed model independently. -/
theorem incompatible (latA latB timeA timeB : Int)
    (h : separated latA latB timeA timeB)
    (same : Prop)
    (speed_bound : same → 110 * (latA - latB).natAbs ≤ 350 * (timeA - timeB).natAbs) :
    ¬ same := by
  intro hs
  have := speed_bound hs
  exact Nat.not_le_of_gt h.2 this

/-- The arithmetic claim also applies when two flight records are asserted to
refer to the same airframe; that linkage is a premise, not a CSV conclusion. -/
theorem inconsistent_tail (latA latB timeA timeB : Int)
    (h : separated latA latB timeA timeB) (sameTail : Prop)
    (tail_speed_bound : sameTail → 110 * (latA - latB).natAbs ≤ 350 * (timeA - timeB).natAbs) :
    ¬ sameTail := incompatible _ _ _ _ h sameTail tail_speed_bound

end Tracking

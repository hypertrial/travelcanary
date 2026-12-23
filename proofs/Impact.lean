import Lean

namespace Impact

/-- Exceeding the clamped cap means exceeding both zero and the prior delay. -/
theorem cap_exceeded (previous late : Int) :
    max 0 previous < late ↔ 0 < late ∧ previous < late := by
  omega

/-- The computed minimum turn is the least nonnegative value satisfying its input bound. -/
theorem minimum_turn (required turn : Int) :
    0 ≤ max 0 required ∧ required ≤ max 0 required ∧
      (0 ≤ turn → required ≤ turn → max 0 required ≤ turn) := by
  omega

/-- The turn expression rearranges the assumed propagation equation. -/
theorem turn_rearrangement (current previous elapsed arrival late : Int) :
    current - previous - elapsed - arrival + late =
      current - (previous + elapsed + arrival) + late := by
  omega

end Impact

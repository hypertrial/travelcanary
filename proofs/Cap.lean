import Lean

namespace Cap

/-- The clamped value is the least nonnegative integer at least the input. -/
theorem clamp_spec (x y : Int) :
    0 ≤ max 0 x ∧ x ≤ max 0 x ∧ (0 ≤ y → x ≤ y → max 0 x ≤ y) := by
  omega

/-- A reported range encloses every value if each incremental min/max does. -/
theorem extend_range (lo hi x v : Int) (hlo : lo ≤ v) (hhi : v ≤ hi) :
    min lo x ≤ v ∧ v ≤ max hi x := by
  omega

/-- A range cannot exclude the value used to extend it. -/
theorem includes_new (lo hi x : Int) : min lo x ≤ x ∧ x ≤ max hi x := by
  omega

/-- Rearrangement of the conditional turn calculation. -/
theorem turn_equiv (rs rt rst ps pt pst elapsed arrival late : Int) :
    rs + (rt - rst) - ps - (pt - pst) - elapsed - arrival + late =
      (rs - rst) + rt - (ps - pst) - pt - elapsed - arrival + late := by
  omega

end Cap

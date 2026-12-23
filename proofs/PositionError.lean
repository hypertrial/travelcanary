import Lean

namespace PositionError

/-- Nanodegrees and microseconds. The two measurements can each be off
by 0.1 degree and 60 seconds. Ground speed is bounded by 500 m/s. -/
def screen (a b t u : Int) : Prop :=
  2000000000 < (a - b).natAbs ∧ (t - u).natAbs ≤ 60000000

instance (a b t u : Int) : Decidable (screen a b t u) := by
  unfold screen
  infer_instance

theorem robust (a b t u x y s r : Int) (h : screen a b t u)
    (ha : (x - a).natAbs ≤ 100000000) (hb : (y - b).natAbs ≤ 100000000)
    (ht : (s - t).natAbs ≤ 60000000) (hu : (r - u).natAbs ≤ 60000000) :
    500 * (s - r).natAbs < 110 * (x - y).natAbs := by
  unfold screen at h
  omega

end PositionError

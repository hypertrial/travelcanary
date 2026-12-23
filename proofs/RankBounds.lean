import Lean

namespace RankBounds

structure Interval where
  lower : Int
  value : Int
  upper : Int

def actual (target : Int) : List Interval → Nat
  | [] => 0
  | x :: xs => (if x.value < target then 1 else 0) + actual target xs

def definite (target : Int) : List Interval → Nat
  | [] => 0
  | x :: xs => (if x.upper < target then 1 else 0) + definite target xs

def possible (target : Int) : List Interval → Nat
  | [] => 0
  | x :: xs => (if x.lower < target then 1 else 0) + possible target xs

/-- The strict comparisons implement competition ranks and preserve endpoint ties.
    Counts exclude the target carrier. These bounds need not be jointly attainable. -/
theorem rank_sound (xs : List Interval) (lo value hi : Int)
    (targetLow : lo ≤ value) (targetHigh : value ≤ hi)
    (valid : ∀ x ∈ xs, x.lower ≤ x.value ∧ x.value ≤ x.upper) :
    definite lo xs ≤ actual value xs ∧ actual value xs ≤ possible hi xs := by
  induction xs with
  | nil => simp [definite, actual, possible]
  | cons x xs ih =>
    have hx := valid x (by simp)
    have hxs : ∀ y ∈ xs, y.lower ≤ y.value ∧ y.value ≤ y.upper := by
      intro y hy
      exact valid y (by simp [hy])
    have rest := ih hxs
    simp only [definite, actual, possible]
    split <;> split <;> split <;> omega

end RankBounds

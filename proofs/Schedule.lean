import Lean

namespace Schedule

/-- Zero-based continuous quantile position, represented in tenths. -/
def position (n p : Nat) : Nat := (n - 1) * p

theorem position_decomposition (n p : Nat) :
    position n p = 10 * (position n p / 10) + position n p % 10 := by
  have h := Nat.mod_add_div (position n p) 10
  omega

theorem position_remainder (n p : Nat) : position n p % 10 < 10 := by omega

theorem median_position (n : Nat) (h : 0 < n) :
    position n 5 % 10 = if n % 2 = 0 then 5 else 0 := by
  unfold position
  split <;> omega

/-- Linear interpolation numerator, with denominator ten. -/
def interpolate (lower upper : Int) (remainder : Int) : Int :=
  (10 - remainder) * lower + remainder * upper

theorem median_even (lower upper : Int) :
    interpolate lower upper 5 = 5 * (lower + upper) := by
  simp [interpolate]; omega

theorem median_exact (value : Int) : interpolate value value 0 = 10 * value := by
  simp [interpolate]

/-- Inputs use tenths of minutes, so the 15 minute threshold is 150. -/
theorem threshold (departure elapsed benchmark : Int) :
    departure + elapsed - benchmark ≥ 150 ↔ departure + elapsed ≥ benchmark + 150 := by
  omega

theorem transition_conservation (observed adjusted newlyLate newlyOnTime : Int)
    (h : adjusted + newlyOnTime = observed + newlyLate) :
    adjusted - observed = newlyLate - newlyOnTime := by omega

theorem rate_conservation (n late onTime : Nat) (h : n = late + onTime) :
    late ≤ n ∧ onTime ≤ n := by omega

def flag (b : Bool) : Int := if b then 1 else 0

def observed (xs : List (Bool × Bool)) : Int := (xs.map (fun x => flag x.1)).sum
def adjusted (xs : List (Bool × Bool)) : Int := (xs.map (fun x => flag x.2)).sum
def newlyLate (xs : List (Bool × Bool)) : Int :=
  (xs.map (fun x => flag (!x.1 && x.2))).sum
def newlyOnTime (xs : List (Bool × Bool)) : Int :=
  (xs.map (fun x => flag (x.1 && !x.2))).sum

theorem transitions (xs : List (Bool × Bool)) :
    adjusted xs - observed xs = newlyLate xs - newlyOnTime xs := by
  induction xs with
  | nil => simp [adjusted, observed, newlyLate, newlyOnTime]
  | cons x xs ih =>
    rcases x with ⟨a, b⟩
    cases a <;> cases b <;>
      simp [adjusted, observed, newlyLate, newlyOnTime, flag] at * <;> omega

theorem aggregate_conservation (xs ys : List Int) :
    (xs ++ ys).sum = xs.sum + ys.sum := List.sum_append

end Schedule

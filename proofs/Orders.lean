import Lean

namespace Orders

/-- All Boolean choices for `n` independent binary clock folds. -/
def choices : Nat → List (List Bool)
  | 0 => [[]]
  | n + 1 => (choices n).map (false :: ·) ++ (choices n).map (true :: ·)

/-- The recursive enumeration contains exactly the Boolean vectors of length `n`. -/
theorem choices_complete (n : Nat) (xs : List Bool) :
    xs ∈ choices n ↔ xs.length = n := by
  induction n generalizing xs with
  | zero => cases xs <;> simp [choices]
  | succ n ih =>
    cases xs with
    | nil => simp [choices]
    | cons x xs =>
      cases x <;> simp [choices, ih]

/-- The enumeration visits 2^n vectors, including one empty vector at n = 0. -/
theorem choices_count (n : Nat) : (choices n).length = 2 ^ n := by
  induction n with
  | zero => simp [choices]
  | succ n ih => simp [choices, ih, Nat.pow_succ, Nat.mul_comm, Nat.two_mul]

/-- An interval has a start and finish in the same integer time units. -/
abbrev Interval := Int × Int

/-- For an already ordered sequence, every earlier finish must be no later
than every subsequent start. Equality is permitted, as in the SQL screen. -/
def feasible (intervals : List Interval) : Prop :=
  intervals.Pairwise (fun earlier later => earlier.2 ≤ later.1)

instance (intervals : List Interval) : Decidable (feasible intervals) := by
  unfold feasible
  infer_instance

/-- Select feasible choice vectors using the supplied interval construction.
The caller supplies the sorting and clock-bound interpretation. -/
def feasibleChoices (n : Nat) (intervals : List Bool → List Interval) : List (List Bool) :=
  (choices n).filter (fun xs => decide (feasible (intervals xs)))

/-- Filtering is sound and complete relative to the given interval construction. -/
theorem feasibleChoices_spec (n : Nat) (intervals : List Bool → List Interval)
    (xs : List Bool) :
    xs ∈ feasibleChoices n intervals ↔ xs.length = n ∧ feasible (intervals xs) := by
  simp [feasibleChoices, choices_complete]

/-- The pairwise specification matches checking the current start against
all preceding finishes, expressed by reversing the already ordered list. -/
theorem feasible_reverse (intervals : List Interval) :
    feasible intervals ↔ intervals.reverse.Pairwise (fun later earlier => earlier.2 ≤ later.1) := by
  simp [feasible, List.pairwise_reverse]

end Orders

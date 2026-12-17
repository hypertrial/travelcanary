import Lean

namespace TravelCanary

def lowerSum (bounds : List (Nat × Nat)) : Nat := (bounds.map Prod.fst).sum
def upperSum (bounds : List (Nat × Nat)) : Nat := (bounds.map Prod.snd).sum
def feasible (target : Nat) (bounds : List (Nat × Nat)) : Bool :=
  bounds.all (fun p => p.1 ≤ p.2) && (lowerSum bounds ≤ target) && (target ≤ upperSum bounds)

theorem feasibility (t : Nat) (b : List (Nat × Nat)) :
    feasible t b = true ↔ (∀ p ∈ b, p.1 ≤ p.2) ∧ lowerSum b ≤ t ∧ t ≤ upperSum b := by
  simp [feasible, List.all_eq_true, and_assoc]

theorem aggregate_lower (a b : List (Nat × Nat)) : lowerSum (a ++ b) = lowerSum a + lowerSum b := by
  simp [lowerSum]
theorem aggregate_upper (a b : List (Nat × Nat)) : upperSum (a ++ b) = upperSum a + upperSum b := by
  simp [upperSum]
inductive Outcome where
  | onTime | cancelled | diverted | late
  deriving DecidableEq

def countOutcome (wanted : Outcome) (flights : List Outcome) : Nat :=
  (flights.filter (fun flight => flight == wanted)).length

theorem population_conservation (flights : List Outcome) :
    countOutcome .onTime flights + countOutcome .cancelled flights +
    countOutcome .diverted flights + countOutcome .late flights = flights.length := by
  induction flights with
  | nil => simp [countOutcome]
  | cons flight flights ih =>
    cases flight <;> simp [countOutcome] at * <;> omega

theorem allocation_conservation (rows : List (List Nat)) (scale : Nat)
    (perFlight : ∀ row ∈ rows, row.sum = scale) :
    (rows.map List.sum).sum = rows.length * scale := by
  induction rows with
  | nil => simp
  | cons row rows ih =>
    have hrow := perFlight row (by simp)
    have htail : ∀ r ∈ rows, r.sum = scale := by
      intro r hr
      exact perFlight r (by simp [hr])
    have rest := ih htail
    simp only [List.map_cons, List.sum_cons, List.length_cons]
    rw [hrow, rest, Nat.succ_mul]
    omega

theorem fractional_ranking (a b c d : Rat) (hb : 0 < b) (hd : 0 < d) :
    a / b < c / d ↔ a * d < c * b := by
  rw [Rat.div_lt_iff hb]
  have identity : c / d * b = (c * b) / d := by
    rw [Rat.div_def, Rat.div_def, Rat.mul_assoc, Rat.mul_comm (d⁻¹) b, ← Rat.mul_assoc]
  rw [identity, Rat.lt_div_iff hd]

theorem fractional_ranking_le (a b c d : Rat) (hb : 0 < b) (hd : 0 < d) :
    a / b ≤ c / d ↔ a * d ≤ c * b := by
  rw [← Rat.not_lt, ← Rat.not_lt]
  rw [fractional_ranking c d a b hd hb]

theorem rounding_bound (pairs : List (Nat × Nat)) (e : Nat)
    (h : ∀ p ∈ pairs, p.1 ≤ p.2 + e) :
    lowerSum pairs ≤ upperSum pairs + pairs.length * e := by
  induction pairs with
  | nil => simp [lowerSum, upperSum]
  | cons p ps ih =>
    have hp : p.1 ≤ p.2 + e := h p (by simp)
    have hs : ∀ q ∈ ps, q.1 ≤ q.2 + e := by
      intro q hq
      exact h q (by simp [hq])
    have rest := ih hs
    simp [lowerSum, upperSum] at rest ⊢
    rw [Nat.add_mul]
    simp
    omega

theorem timing_identity (departure elapsed arrival : Int)
    (h : arrival = departure + elapsed) : arrival - departure = elapsed := by omega

theorem rounding_bound_reverse (pairs : List (Nat × Nat)) (e : Nat)
    (h : ∀ p ∈ pairs, p.2 ≤ p.1 + e) :
    upperSum pairs ≤ lowerSum pairs + pairs.length * e := by
  induction pairs with
  | nil => simp [lowerSum, upperSum]
  | cons p ps ih =>
    have hp : p.2 ≤ p.1 + e := h p (by simp)
    have hs : ∀ q ∈ ps, q.2 ≤ q.1 + e := by
      intro q hq
      exact h q (by simp [hq])
    have rest := ih hs
    simp [lowerSum, upperSum] at rest ⊢
    rw [Nat.add_mul]
    simp
    omega

theorem flight_delay_identity (actualArrival scheduledArrival actualDeparture scheduledDeparture : Int) :
    (actualArrival - scheduledArrival) - (actualDeparture - scheduledDeparture) =
      (actualArrival - actualDeparture) - (scheduledArrival - scheduledDeparture) := by omega

inductive Attainable : List (Nat × Nat) → Nat → Prop where
  | nil : Attainable [] 0
  | cons {lo hi rest x sum} : lo ≤ x → x ≤ hi → Attainable rest sum →
      Attainable ((lo, hi) :: rest) (x + sum)

theorem lower_le_upper (bounds : List (Nat × Nat))
    (valid : ∀ p ∈ bounds, p.1 ≤ p.2) : lowerSum bounds ≤ upperSum bounds := by
  induction bounds with
  | nil => simp [lowerSum, upperSum]
  | cons p ps ih =>
    have hp := valid p (by simp)
    have hs : ∀ q ∈ ps, q.1 ≤ q.2 := by
      intro q hq
      exact valid q (by simp [hq])
    have tail := ih hs
    simp [lowerSum, upperSum] at tail ⊢
    omega

theorem attainability (bounds : List (Nat × Nat)) (target : Nat)
    (valid : ∀ p ∈ bounds, p.1 ≤ p.2)
    (lower : lowerSum bounds ≤ target) (upper : target ≤ upperSum bounds) :
    Attainable bounds target := by
  induction bounds generalizing target with
  | nil =>
    simp [lowerSum, upperSum] at lower upper
    have : target = 0 := by omega
    subst target
    exact .nil
  | cons p ps ih =>
    rcases p with ⟨lo, hi⟩
    have hp : lo ≤ hi := valid (lo, hi) (by simp)
    have hs : ∀ q ∈ ps, q.1 ≤ q.2 := by
      intro q hq
      exact valid q (by simp [hq])
    have tailvalid := lower_le_upper ps hs
    change lo + lowerSum ps ≤ target at lower
    change target ≤ hi + upperSum ps at upper
    let x := min hi (target - lowerSum ps)
    have hx₁ : lo ≤ x := by dsimp [x]; omega
    have hx₂ : x ≤ hi := by dsimp [x]; omega
    have hsum₁ : lowerSum ps ≤ target - x := by dsimp [x]; omega
    have hsum₂ : target - x ≤ upperSum ps := by
      dsimp [x]
      omega
    have hxt : x ≤ target := by dsimp [x]; omega
    have ht : x + (target - x) = target := by omega
    rw [← ht]
    exact .cons hx₁ hx₂ (ih _ hs hsum₁ hsum₂)

theorem attainable_bounds {bounds : List (Nat × Nat)} {target : Nat}
    (h : Attainable bounds target) :
    (∀ p ∈ bounds, p.1 ≤ p.2) ∧ lowerSum bounds ≤ target ∧ target ≤ upperSum bounds := by
  induction h with
  | nil => simp [lowerSum, upperSum]
  | @cons lo hi rest x total hlo hhi hrest ih =>
    rcases ih with ⟨valid, low, high⟩
    refine ⟨?_, ?_, ?_⟩
    · intro p hp
      simp only [List.mem_cons] at hp
      rcases hp with rfl | hmem
      · simp only
        omega
      · exact valid p hmem
    · change lo + lowerSum rest ≤ x + total
      omega
    · change x + total ≤ hi + upperSum rest
      omega

theorem feasible_iff_attainable (target : Nat) (bounds : List (Nat × Nat)) :
    feasible target bounds = true ↔ Attainable bounds target := by
  rw [feasibility]
  constructor
  · intro ⟨valid, low, high⟩
    exact attainability bounds target valid low high
  · intro h
    exact attainable_bounds h

end TravelCanary

namespace TravelCanary

-- These results are conditional on eligibility and preservation of reporting codes.
theorem late_zero_conflict (delay : Nat) (causes : List Nat) (late : 15 ≤ delay)
    (zeros : ∀ n ∈ causes, n = 0) : causes.sum ≠ delay := by
  have sum_zero : causes.sum = 0 := by
    induction causes with
    | nil => rfl
    | cons n ns ih =>
      have h : n = 0 := zeros n (by simp)
      have rest := ih (by intro x hx; exact zeros x (by simp [hx]))
      simp [h, rest]
  omega

theorem return_status_conflict (landings cancelled : Nat)
    (directive : landings = 9 → cancelled = 1)
    (record : landings = 9) : cancelled ≠ 0 := by
  have := directive record
  omega

-- June 2026 Table 6A. Each reported denominator and all peer counts are held fixed.
-- The two neighbors in the published ordering switch places at seven.
theorem southwest_ahead (k : Nat) :
    (744 + k) * 72791 < 452 * 120933 ↔ k ≤ 6 := by omega

theorem united_ahead (k : Nat) :
    452 * 120933 < (744 + k) * 72791 ↔ 7 ≤ k := by omega

-- All eleven other operating carriers in the order shown in Table 6A.
def peers : List (Nat × Nat) :=
  [(69, 12663), (452, 72791), (196, 29891), (1009, 90247),
   (1035, 73673), (316, 20804), (382, 19104), (2281, 86464),
   (993, 29207), (1105, 30929), (1437, 20871)]

def rank (k : Nat) : Nat :=
  1 + (peers.filter fun p => p.1 * 120933 < (744 + k) * p.2).length

theorem all_scenarios :
    ∀ k : Fin 20, rank k.val = if k.val < 7 then 2 else 3 := by decide

-- Among these scenarios there is no tied rate involving Southwest.
theorem no_ties :
    ∀ k : Fin 20, peers.all (fun p => p.1 * 120933 != (744 + k.val) * p.2) = true := by decide


end TravelCanary

import Lean
namespace Future
inductive Result where | inconclusive | agreement | refuted deriving DecidableEq

def classify (agreements contradictions : Nat) : Result :=
  if contradictions > 0 then .refuted else if agreements > 0 then .agreement else .inconclusive

theorem contradiction_refutes (a c : Nat) (h : c > 0) : classify a c = .refuted := by
  simp [classify, h]
theorem empty_inconclusive : classify 0 0 = .inconclusive := by decide
theorem agreement_iff (a c : Nat) : classify a c = .agreement ↔ 0 < a ∧ c = 0 := by
  unfold classify
  by_cases hc : 0 < c
  · simp [hc, Nat.ne_of_gt hc]
  · have hz : c = 0 := by omega
    by_cases ha : 0 < a <;> simp [hz, ha]

-- Times in seconds since midnight UTC on December 1, with a five-minute margin.
def covered (start finish : Int) : Prop :=
  0 ≤ start - 300 ∧ start < finish ∧ finish + 300 < 23 * 86400

theorem entire_window (s f t : Int) (h : covered s f)
    (lo : s - 300 ≤ t) (hi : t ≤ f + 300) : 0 ≤ t ∧ t < 23 * 86400 := by
  unfold covered at h
  omega

theorem replay (xs ys : List Bool) :
    (xs ++ ys).count true = xs.count true + ys.count true ∧
    (xs ++ ys).count false = xs.count false + ys.count false := by simp
#print axioms contradiction_refutes
#print axioms empty_inconclusive
#print axioms agreement_iff
#print axioms entire_window
#print axioms replay
end Future

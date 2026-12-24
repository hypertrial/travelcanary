import Lean

namespace Identity4

/-- A union census subtracts the overlap once. -/
theorem union_census (screened prior overlap onlyScreen onlyPrior union : Nat)
    (a : screened = overlap + onlyScreen)
    (b : prior = overlap + onlyPrior)
    (c : union = overlap + onlyScreen + onlyPrior) :
    union + overlap = screened + prior := by omega

/-- Unresolved identities cannot be counted as verified agreements. -/
theorem uncertainty_interval (confirmed unresolved errors : Nat)
    (h : errors ≤ unresolved) :
    confirmed ≤ confirmed + errors ∧ confirmed + errors ≤ confirmed + unresolved := by omega

/-- Adjacent-day observations constrain a single monotone change only under that model. -/
theorem adjacent_cut (cut : Nat) (old : 21 < cut) (new : cut ≤ 22) : cut = 22 := by omega

#print axioms union_census
#print axioms uncertainty_interval
#print axioms adjacent_cut
end Identity4

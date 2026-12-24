import Lean

namespace Mechanism4
/-- Identical public output can result from either stage applying the change. -/
def published (carrier processor : String → String) (raw : String) := processor (carrier raw)

theorem stage_indistinguishable (change : String → String) (raw : String) :
    published change id raw = published id change raw := rfl

/-- Counts of matched and unmatched legs partition the observed population. -/
theorem partition (matched unmatched total : Nat) (h : total = matched + unmatched) :
    matched ≤ total ∧ unmatched ≤ total := by omega

/-- One observed counterexample rules out universal agreement. -/
theorem counterexample {α : Type} (agrees : α → Prop) (x : α) (h : ¬ agrees x) :
    ¬ ∀ y, agrees y := by
  intro all
  exact h (all x)

#print axioms stage_indistinguishable
#print axioms partition
#print axioms counterexample
end Mechanism4

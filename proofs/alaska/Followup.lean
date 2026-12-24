import Lean

namespace Followup

/-- Competing stages can produce identical published fields for every input. -/
def published (carrier processor : String → String) (raw : String) := processor (carrier raw)

theorem stage_ambiguity (change : String → String) (raw : String) :
    published change id raw = published id change raw := rfl

/-- Two copies of the same final observation do not distinguish the stages. -/
theorem shared_products (change : String → String) (raw : String) :
    (published change id raw, published change id raw) =
    (published id change raw, published id change raw) := rfl

/-- If two possible assignments yield the same observed key, no deterministic
    classifier on that key alone can always recover the assignment. -/
theorem collision (observe decide : String → String) (a b : String)
    (distinct : a ≠ b) (same : observe a = observe b) :
    ¬ (decide (observe a) = a ∧ decide (observe b) = b) := by
  intro h
  exact distinct (h.1.symm.trans ((congrArg decide same).trans h.2))

theorem census (known unknown actual : Nat) (h : actual ≤ unknown) :
    known ≤ known + actual ∧ known + actual ≤ known + unknown := by omega

theorem day_boundary (cut : Nat) (old : 21 < cut) (new : cut ≤ 22) :
    cut = 22 := by omega

#print axioms stage_ambiguity
#print axioms shared_products
#print axioms collision
#print axioms census
#print axioms day_boundary
end Followup

import Lean

namespace Fleet

/-- Inputs are extracted serials, numeric Mode S addresses and calendar ordinals.
    No assumption about continuous registration is derived from these dates. -/
structure Leg where
  annual : Nat
  registry : Nat
  expected : Nat
  observed : Nat
  issued : Nat
  service : Nat
  expiry : Nat

def consistent (x : Leg) : Bool :=
  x.annual == x.registry && x.expected == x.observed &&
  decide (x.issued ≤ x.service ∧ x.service ≤ x.expiry)

def test (p : Leg × Leg) : Bool :=
  consistent p.1 && consistent p.2 && p.1.annual != p.2.annual && p.1.observed != p.2.observed

theorem sound (xs : List (Leg × Leg)) (h : xs.all test = true)
    (a b : Leg) (mem : (a,b) ∈ xs) :
    a.registry ≠ b.registry ∧ a.expected ≠ b.expected ∧
    (a.issued ≤ a.service ∧ a.service ≤ a.expiry) ∧
    (b.issued ≤ b.service ∧ b.service ≤ b.expiry) := by
  have ok := List.all_eq_true.mp h (a,b) mem
  simp [test, consistent] at ok
  omega

end Fleet
#print axioms Fleet.sound

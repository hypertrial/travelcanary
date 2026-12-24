import Lean

namespace MainlandBound

/-- The gate requires a nonempty frame and a strict bound below one percent. -/
def eligible (population upper : Nat) : Prop :=
  0 < population ∧ 100 * upper < population

/-- Both flight endpoints must satisfy their independently established test. -/
def bothEndpoints (origin destination : Prop) : Prop := origin ∧ destination

theorem strict_decision (population upper : Nat) (h : eligible population upper) :
    100 * upper < population := h.2

theorem equality_rejected (population upper : Nat) (h : 100 * upper = population) :
    ¬ eligible population upper := by
  intro gate
  exact Nat.ne_of_lt gate.2 h

theorem empty_rejected (upper : Nat) : ¬ eligible 0 upper := by
  intro gate
  exact Nat.not_lt_zero 0 gate.1

theorem endpoint_origin (origin destination : Prop) (h : bothEndpoints origin destination) :
    origin := h.1

theorem endpoint_destination (origin destination : Prop) (h : bothEndpoints origin destination) :
    destination := h.2

end MainlandBound

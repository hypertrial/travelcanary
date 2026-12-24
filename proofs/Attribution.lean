import Lean

namespace Attribution

/-- Under a specified prior-arrival cap, at least this many minutes are outside it. -/
def excess (m c : Nat) := m - c

theorem conservation (m c : Nat) : excess m c + min m c = m := by
  unfold excess
  omega

theorem amongHistories (m lo hi c : Nat) (lower : lo ≤ c) (upper : c ≤ hi) :
    excess m hi ≤ excess m c ∧ excess m c ≤ excess m lo := by
  unfold excess
  omega

/-- One defensible witness is enough to defeat a universal exclusion. -/
theorem witness (m c : Nat) (caps : List Nat) (member : c ∈ caps) (fits : m ≤ c) :
    ¬ (∀ a ∈ caps, excess m a > 0) := by
  intro all
  have h := all c member
  unfold excess at h
  omega

/-- Treating the missing bound as any natural gives both possible outcomes. -/
theorem unidentified (m : Nat) (h : 0 < m) :
    (∃ c, excess m c = 0) ∧ (∃ c, excess m c > 0) := by
  exact ⟨⟨m, Nat.sub_self m⟩, ⟨0, by simpa [excess] using h⟩⟩

theorem missingLabels (knownErrors unknown observedErrors : Nat)
    (h : observedErrors ≤ unknown) :
    knownErrors ≤ knownErrors + observedErrors ∧
    knownErrors + observedErrors ≤ knownErrors + unknown := by omega

end Attribution

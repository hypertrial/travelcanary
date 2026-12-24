import Lean

namespace Alaska

/-- Counts are supplied as evidence classifications; no source fact is assumed here. -/
structure Counts where
  population : Nat
  confirmed : Nat
  wrong : Nat
  unresolved : Nat

def accounted (c : Counts) : Prop := c.confirmed + c.wrong + c.unresolved = c.population

def belowOnePercent (c : Counts) : Prop := 100 * (c.wrong + c.unresolved) < c.population

theorem adverse_bound (c : Counts) (actual : Nat)
    (h : actual ≤ c.wrong + c.unresolved) (small : belowOnePercent c) :
    100 * actual < c.population := by
  unfold belowOnePercent at small
  omega

/-- Leg statuses are input classifications, including ambiguous evidence. -/
inductive Status where
  | confirmed | wrong | unresolved | ambiguous
  deriving DecidableEq

def pairStatus (a b : Status) : Status :=
  if a = .wrong ∨ b = .wrong then .wrong
  else if a = .confirmed ∧ b = .confirmed then .confirmed
  else .unresolved

theorem pair_wrong_iff (a b : Status) :
    pairStatus a b = .wrong ↔ a = .wrong ∨ b = .wrong := by
  cases a <;> cases b <;> decide

theorem pair_confirmed_iff (a b : Status) :
    pairStatus a b = .confirmed ↔ a = .confirmed ∧ b = .confirmed := by
  cases a <;> cases b <;> decide

theorem pair_unresolved_iff (a b : Status) :
    pairStatus a b = .unresolved ↔
      a ≠ .wrong ∧ b ≠ .wrong ∧ ¬ (a = .confirmed ∧ b = .confirmed) := by
  cases a <;> cases b <;> decide

/-- A transition day is after each old observation and no later than each new one. -/
def possible (oldDays newDays : List Nat) (day : Nat) : Prop :=
  1 ≤ day ∧ day ≤ 31 ∧ (∀ d ∈ oldDays, d < day) ∧ (∀ d ∈ newDays, day ≤ d)

/-- Adjacent observed old/new days identify any feasible single-switch day. -/
theorem adjacent_unique (oldDays newDays : List Nat) (old day : Nat)
    (hold : old ∈ oldDays) (hnew : old + 1 ∈ newDays)
    (hpossible : possible oldDays newDays day) : day = old + 1 := by
  have hl := hpossible.2.2.1 old hold
  have hu := hpossible.2.2.2 (old + 1) hnew
  omega

end Alaska

import Lean

namespace Audit
inductive Outcome where
  | onTime | late | cancelled | diverted | unknown
  deriving DecidableEq, Repr

def classify (c d a f : Option Int) : Outcome :=
  match c, d with
  | some 1, some 0 => .cancelled
  | some 0, some 1 => .diverted
  | some 0, some 0 =>
    match a, f with
    | some a, some 0 => if a < 15 then .onTime else .unknown
    | some a, some 1 => if a ≥ 15 then .late else .unknown
    | _, _ => .unknown
  | _, _ => .unknown

theorem classify_cancelled (c d a f : Option Int) :
    classify c d a f = .cancelled ↔ c = some 1 ∧ d = some 0 := by
  simp only [classify]
  split <;> simp_all
  all_goals try (split <;> simp_all)
  all_goals try (split <;> simp_all)
  all_goals split <;> try simp_all <;> try (split <;> simp_all)
  all_goals split <;> simp_all

theorem classify_diverted (c d a f : Option Int) :
    classify c d a f = .diverted ↔ c = some 0 ∧ d = some 1 := by
  simp only [classify]
  split <;> simp_all
  all_goals try (split <;> simp_all)
  all_goals try (split <;> simp_all)
  all_goals split <;> try simp_all <;> try (split <;> simp_all)
  all_goals split <;> simp_all

theorem classify_on_time (c d a f : Option Int) :
    classify c d a f = .onTime ↔ c = some 0 ∧ d = some 0 ∧ (∃ n, a = some n ∧ f = some 0 ∧ n < 15) := by
  simp only [classify]
  split <;> simp_all
  all_goals try (split <;> simp_all)
  all_goals try (split <;> simp_all)

theorem classify_late (c d a f : Option Int) :
    classify c d a f = .late ↔ c = some 0 ∧ d = some 0 ∧ (∃ n, a = some n ∧ f = some 1 ∧ n ≥ 15) := by
  simp only [classify]
  split <;> simp_all
  all_goals try (split <;> simp_all)
  all_goals try (split <;> simp_all)

theorem classify_unknown (c d a f : Option Int) :
    classify c d a f = .unknown ↔ classify c d a f ≠ .cancelled ∧ classify c d a f ≠ .diverted ∧ classify c d a f ≠ .onTime ∧ classify c d a f ≠ .late := by
  cases h : classify c d a f <;> simp

def counts (o : Outcome) (xs : List Outcome) : Nat :=
  (xs.filter (· == o)).length

theorem conservation (xs : List Outcome) :
    counts .onTime xs + counts .late xs + counts .cancelled xs +
      counts .diverted xs + counts .unknown xs = xs.length := by
  induction xs with
  | nil => simp [counts]
  | cons x xs ih => cases x <;> simp [counts] at * <;> omega

theorem merge (o : Outcome) (xs ys : List Outcome) :
    counts o (xs ++ ys) = counts o xs + counts o ys := by simp [counts]

def check (b : Bool) : String := if b then "pass" else "fail"
def delayCheck (a dep actual scheduled : Option Int) : String :=
  match a, dep, actual, scheduled with
  | some a, some d, some t, some s => check (d + t - s == a)
  | _, _, _, _ => "unknown"
def elapsedCheck (actual air out inn : Option Int) : String :=
  match actual, air, out, inn with
  | some t, some a, some o, some i => check (a + o + i == t)
  | _, _, _, _ => "unknown"
def causeCheck (arrival : Int) (causes : List (Option Int)) : String :=
  match causes.mapM id with
  | none => "unknown"
  | some cs => if cs.any (· < 0) then "unknown" else check (cs.sum == arrival)

theorem delay_pass (a d t s : Int) : delayCheck (some a) (some d) (some t) (some s) = "pass" ↔ d + t - s = a := by
  simp [delayCheck, check]
theorem elapsed_pass (t a o i : Int) : elapsedCheck (some t) (some a) (some o) (some i) = "pass" ↔ a + o + i = t := by
  simp [elapsedCheck, check]

theorem cause_pass (arrival : Int) (causes : List (Option Int)) :
    causeCheck arrival causes = "pass" ↔
      ∃ cs, causes.mapM id = some cs ∧ (∀ c ∈ cs, 0 ≤ c) ∧ cs.sum = arrival := by
  cases h : causes.mapM id with
  | none => simp [causeCheck, h]
  | some cs =>
    simp only [causeCheck, h, List.any_eq_true, decide_eq_true_eq, check, Option.some.injEq]
    by_cases bad : ∃ x ∈ cs, x < 0
    · simp [bad]; obtain ⟨x, hx, hn⟩ := bad; intro all; have := all x hx; omega
    · simp [bad]
      intro _ x hx
      have hn : ¬ x < 0 := by intro hl; exact bad ⟨x, hx, hl⟩
      omega

def render : Outcome → String
  | .onTime => "on_time" | .late => "late" | .cancelled => "cancelled"
  | .diverted => "diverted" | .unknown => "unknown"

def process (xs : List (Option Int)) : Option String := do
  match xs with
  | [c,d,a,f,dep,actual,scheduled,air,out,inn,_landings,ca,wx,nas,sec,late] =>
    let outcome := classify c d a f
    let checks : String × String × String := match outcome, a with
      | .onTime, _ => (delayCheck a dep actual scheduled, elapsedCheck actual air out inn, "na")
      | .late, some arrival => (delayCheck a dep actual scheduled, elapsedCheck actual air out inn, causeCheck arrival [ca,wx,nas,sec,late])
      | _, _ => ("na", "na", "na")
    pure s!"{render outcome} {checks.1} {checks.2.1} {checks.2.2}"
  | _ => none

def parseField (s : String) : Option (Option Int) :=
  if s == "x" then some none else s.toInt?.map some

def main : IO UInt32 := do
  let stdin ← IO.getStdin
  let stdout ← IO.getStdout
  let stderr ← IO.getStderr
  repeat
    let line ← stdin.getLine
    if line.isEmpty then return 0
    let words := (line.trimAscii.toString.splitOn " ").filter (!·.isEmpty)
    match words.mapM parseField >>= process with
    | some result =>
      stdout.putStrLn result
      stdout.flush
    | none =>
      stderr.putStrLn "invalid audit input"
      return 1
end Audit

def main : IO UInt32 := Audit.main

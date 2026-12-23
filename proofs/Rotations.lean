import Lean

namespace Rotations

/-- The nonnegative inherited-delay cap. -/
def bound (p t g : Int) : Int := max 0 (min p (p + t - g))

/-- Minimum nonnegative turn to reach the reported delay before applying the cap. -/
def threshold (p g r : Int) : Int := max 0 (g - p + r)

def excess (d s b : Int) : Int := d + s - b
def overlap (x y : Int) : Int := x - y

theorem feasibility (p t g r : Int) (hp : 0 ≤ p) :
    r ≤ bound p t g ↔ r ≤ p ∧ r ≤ max 0 (p + t - g) := by
  simp only [bound, Int.max_def, Int.min_def]
  repeat' split <;> omega

theorem threshold_minimum (p g r t : Int) :
    0 ≤ t ∧ r ≤ p + t - g ↔ threshold p g r ≤ t := by
  simp only [threshold, Int.max_def]
  split <;> omega

theorem interval_conflict (x y : Int) : overlap x y > 1 ↔ x > y + 1 := by
  simp only [overlap]
  omega

theorem excess_identity (d s b : Int) : excess d s b = d + s - b := rfl

theorem bound_nonnegative (p t g : Int) : 0 ≤ bound p t g := by
  simp [bound, Int.max_def]
  split <;> omega

theorem sum_nonnegative (xs : List Int) (h : ∀ x ∈ xs, 0 ≤ x) : 0 ≤ xs.sum := by
  induction xs with
  | nil => simp
  | cons x xs ih =>
    simp only [List.sum_cons]
    have hx : 0 ≤ x := h x (by simp)
    have hs : 0 ≤ xs.sum := ih (by intro y hy; exact h y (by simp [hy]))
    omega

theorem aggregate (xs ys : List Int) : (xs ++ ys).sum = xs.sum + ys.sum := by
  exact List.sum_append

/-- No ordering of two airborne intervals can satisfy non-overlap even with
one minute of independent endpoint error in either direction. -/
theorem incompatible (a b c d a' b' c' d' : Int)
    (h₁ : b > c + 2) (h₂ : d > a + 2)
    (ha : a' ≤ a + 1) (hb : b - 1 ≤ b') (hc : c' ≤ c + 1) (hd : d - 1 ≤ d') :
    ¬ (b' ≤ c' ∨ d' ≤ a') := by omega

theorem crossing (d s b : Int) :
    excess d s b ≥ 30 ↔ d + s ≥ b + 30 := by
  unfold excess
  omega

def process (xs : List Int) : Option String :=
  match xs with
  | [p,t,g,r,d,s,b,x,y] => some s!"{bound p t g} {threshold p g r} {excess d s b} {overlap x y}"
  | _ => none

def parseInt (s : String) : Option Int :=
  if s.startsWith "+" then (s.drop 1).toString.toNat?.map Int.ofNat else s.toInt?

def main : IO UInt32 := do
  let stdin ← IO.getStdin
  let stdout ← IO.getStdout
  let stderr ← IO.getStderr
  repeat
    let line ← stdin.getLine
    if line.isEmpty then return 0
    let words := ((line.split Char.isWhitespace).toList.map (·.toString)).filter (!·.isEmpty)
    match words.mapM parseInt >>= process with
    | some result =>
      stdout.putStrLn result
      stdout.flush
    | none =>
      stderr.putStrLn "invalid rotations input"
      return 1
end Rotations

def main : IO UInt32 := Rotations.main

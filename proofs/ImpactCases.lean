import Lean

namespace ImpactCases

/-- Grouped conditional cap outcomes: scenario change, before and after exceedance,
record count, and recorded late minutes. These are not claims of aircraft identity. -/
def observed : List (Bool × Bool × Bool × Nat × Nat) :=
  [(false, false, false, 4667, 136865),
   (false, false, true, 4, 260),
   (false, true, false, 1, 123),
   (false, true, true, 272, 11746),
   (true, false, false, 115, 2945),
   (true, true, true, 5, 445)]

example : (observed.map (fun (_, _, _, count, _) => count)).sum = 5064 := by decide
example : ((observed.filter (fun (changed, _, _, _, _) => changed)).map
    (fun (_, _, _, count, _) => count)).sum = 120 := by decide

end ImpactCases
open ImpactCases

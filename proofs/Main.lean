import TravelCanary

def pairs : List Nat → Option (List (Nat × Nat))
  | [] => some []
  | a :: b :: xs => (pairs xs).map (fun tail => (a, b) :: tail)
  | _ => none

def parse (line : String) : Option (Nat × List (Nat × Nat)) := do
  let words := (line.splitOn " ").filter (fun s => !s.isEmpty)
  let nums ← words.mapM String.toNat?
  match nums with
  | target :: rest =>
    let bounds ← pairs rest
    if bounds.isEmpty then none else some (target, bounds)
  | _ => none

def main : IO UInt32 := do
  let stdin ← IO.getStdin
  let stdout ← IO.getStdout
  repeat
    let line ← stdin.getLine
    if line.isEmpty then return 0
    match parse line.trimAscii.toString with
    | none =>
      let stderr ← IO.getStderr
      stderr.putStrLn "invalid input"
      return 1
    | some (target, bounds) =>
      stdout.putStrLn (if TravelCanary.feasible target bounds then "sat" else "unsat")

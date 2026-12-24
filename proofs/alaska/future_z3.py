"""Finite counterexample checks for the synthetic result rule."""

from z3 import And, If, Int, Solver, sat, unsat

a, c = Int("agreements"), Int("contradictions")
result = If(c > 0, 2, If(a > 0, 1, 0))
for name, violation in (
    ("contradiction_refutes", And(c > 0, result != 2)),
    ("empty_inconclusive", And(a == 0, c == 0, result != 0)),
):
    solver = Solver()
    solver.add(a >= 0, c >= 0, violation)
    status = solver.check()
    print(name, status)
    assert status == unsat
solver = Solver()
solver.add(a == 1, c == 1, result == 2)
assert solver.check() == sat
print("contradiction_witness", solver.model())

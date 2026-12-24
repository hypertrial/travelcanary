import itertools
from math import comb

import pytest
from z3 import And, Ints, Not, Or, Solver, unsat

from scripts.mainland_bound import evaluate, sample_indices, upper_wrong_count


def test_exact_bound_independent_enumeration():
    # Count subsets directly rather than using the implementation's tail formula.
    for population in range(1, 10):
        for sampled in range(population + 1):
            for wrong in range(sampled + 1):
                for strata in (1, 3):
                    plausible = []
                    for total_wrong in range(wrong, population + 1):
                        subsets = itertools.combinations(range(population), sampled)
                        lower_tail = sum(sum(i < total_wrong for i in subset) <= wrong for subset in subsets)
                        if 20 * strata * lower_tail > comb(population, sampled):
                            plausible.append(total_wrong)
                    assert upper_wrong_count(population, sampled, wrong, strata) == max(plausible)


def test_strata_census_empty_and_missing():
    assert evaluate([])["eligible"] is False
    assert evaluate([dict(population=0, sampled=0, wrong=0, unresolved=0)])["eligible"] is False
    assert evaluate([dict(population=101, sampled=101, wrong=0, unresolved=1)])["eligible"]
    assert not evaluate([dict(population=100, sampled=100, wrong=0, unresolved=1)])["eligible"]
    assert evaluate([dict(population=10, sampled=0, wrong=0, unresolved=0)])["upper_wrong"] == 10
    with pytest.raises(KeyError):
        evaluate([dict(population=10, sampled=10, wrong=0)])
    with pytest.raises(ValueError):
        evaluate([dict(population=10, sampled=2, wrong=1, unresolved=2)])
    with pytest.raises(ValueError):
        upper_wrong_count(10, 2, 0, 0)


def test_frozen_sample():
    result = sample_indices(100, 25)
    assert result == sample_indices(100, 25)
    assert len(result) == len(set(result)) == 25
    assert all(0 <= i < 100 for i in result)
    with pytest.raises(ValueError):
        sample_indices(3, 4)


def test_z3_gate_and_endpoint_obligations():
    population, upper, origin, destination = Ints("population upper origin destination")
    gate = And(population > 0, 100 * upper < population)
    solver = Solver()
    solver.add(population >= 0, upper >= 0, gate, Or(population == 0, 100 * upper >= population))
    assert solver.check() == unsat
    solver = Solver()
    solver.add(And(origin == 1, destination == 1), Not(And(origin == 1, destination == 1)))
    assert solver.check() == unsat

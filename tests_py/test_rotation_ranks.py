from fractions import Fraction as F
from itertools import product

import pytest

from scripts.rotation_ranks import intervals, rank_bounds


def test_pooled_weights_and_missing_cells():
    cells = [(3, {"A": (2, 1, 0), "B": (1, 1, 1)}), (1, {"A": (1, 1, 1)})]
    result = intervals(cells)
    assert result["A"] == [(F(5, 8), F(5, 8)), (F(1, 4), F(1, 4))]
    assert result["B"] == [(F(3, 4), F(1)), (F(3, 4), F(1))]
    assert rank_bounds({c: v[0] for c, v in result.items()}) == {"A": (1, 1), "B": (2, 2)}


def test_ties_and_all_discrete_completions_are_contained():
    bounds = {"A": (F(0), F(1, 2)), "B": (F(1, 2), F(1, 2)), "C": (F(1, 2), F(1))}
    ranks = rank_bounds(bounds)
    assert ranks == {"A": (1, 1), "B": (1, 2), "C": (1, 3)}
    for values in product(*[[lo, hi] for lo, hi in bounds.values()]):
        for i, carrier in enumerate(bounds):
            actual = 1 + sum(value < values[i] for value in values)
            assert ranks[carrier][0] <= actual <= ranks[carrier][1]


def test_reject_invalid_counts_and_bounds():
    with pytest.raises(ValueError):
        intervals([(2, {"A": (1, 2, 0)})])
    with pytest.raises(ValueError):
        rank_bounds({"A": (F(2), F(1))})

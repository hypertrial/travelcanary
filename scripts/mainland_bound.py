"""Exact finite-population upper bound for the frozen mainland audit.

The confidence statement assumes simple random sampling without replacement in
all nonempty strata and valid adverse adjudication. It does not establish those
assumptions or verify the sampling frame.
"""

import math
import random

SEED = 20261223


def _count(value):
    if type(value) is not int or value < 0:
        raise ValueError("counts must be nonnegative integers")
    return value


def sample_indices(population, size):
    """Return reproducible indices from the frozen ordered sampling frame."""
    _count(population)
    _count(size)
    if size > population:
        raise ValueError("sample exceeds population")
    return sorted(random.Random(SEED).sample(range(population), size))


def upper_wrong_count(population, sampled, wrong, strata_count):
    """Invert the exact one-sided hypergeometric test at alpha=0.05/k.

    Return the greatest population error count whose lower-tail probability is
    strictly greater than alpha. Equality is rejected. Integer arithmetic avoids
    rounding at the decision boundary. An unsampled stratum is wholly adverse.
    """
    for value in (population, sampled, wrong, strata_count):
        _count(value)
    if not strata_count or sampled > population or wrong > sampled:
        raise ValueError("invalid stratum counts")
    if not sampled:
        return population
    denominator = math.comb(population, sampled)

    def accepted(total_wrong):
        lo = max(0, sampled - (population - total_wrong))
        hi = min(wrong, total_wrong)
        tail = sum(
            math.comb(total_wrong, x) * math.comb(population - total_wrong, sampled - x)
            for x in range(lo, hi + 1)
        )
        return 20 * strata_count * tail > denominator

    low, high = wrong, population + 1
    while low + 1 < high:
        mid = (low + high) // 2
        if accepted(mid):
            low = mid
        else:
            high = mid
    return low


def evaluate(strata):
    """Bound the strict accepted-flight frame; each unresolved review is adverse.

    Each stratum supplies population, sampled, wrong and unresolved counts;
    wrong and unresolved are disjoint categories among sampled records. Missing
    counts raise an error instead of silently assuming favorable outcomes.
    """
    strata = list(strata)
    k = sum(_count(s["population"]) > 0 for s in strata)
    bounds = []
    total = 0
    for s in strata:
        population = _count(s["population"])
        sampled = _count(s["sampled"])
        wrong = _count(s["wrong"])
        unresolved = _count(s["unresolved"])
        if sampled > population or wrong + unresolved > sampled:
            raise ValueError("invalid stratum counts")
        total += population
        bounds.append(upper_wrong_count(population, sampled, wrong + unresolved, max(k, 1)))
    upper = sum(bounds)
    return {
        "population": total,
        "upper_wrong": upper,
        "per_stratum": bounds,
        "eligible": total > 0 and 100 * upper < total,
    }

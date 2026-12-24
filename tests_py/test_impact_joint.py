from scripts.impact_joint import Leg, excess, histories


def leg(i, tail="A"):
    return Leg(("2026-01", i), tail, "X", "X", 10 * i, 10 * i, 10 * i + 9, 0, 0, 0, i, 5)


def test_joint_change_can_restore_previous_without_restoring_bound():
    older = leg(1, "B")._replace(lastfin=None)
    prior = leg(2)
    target = leg(3)
    legs = [older, prior, target]
    assert histories(legs, {})[target.key] == (prior.key, 2)
    assert histories(legs, {prior.key: "B"})[target.key] == (None, None)
    assert histories(legs, {prior.key: "B", target.key: "B"})[target.key] == (prior.key, None)
    assert excess(5, None) is None
    assert excess(5, 2) == 3


def test_ties_unknown_and_cancellation():
    prior, target = leg(1), leg(2)
    for other in [leg(3)._replace(st=None), leg(3)._replace(st=20), leg(3)._replace(st=15)]:
        assert histories([prior, target, other], {})[target.key][1] is None
    assert histories([prior, target, leg(3)._replace(st=None, cancelled=1)], {})[target.key][1] == 1

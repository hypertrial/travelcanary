"""Reviewed reporting rules by flight month. A directive is distinct from an observed export layout."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Rules:
    directive: int
    causes: tuple[str, ...]
    export_reviewed: bool


FIVE = ("carrier_delay", "weather", "nas", "security", "late_aircraft")
# Directive 41 adds a sixth category (code K, field AC). Do not infer the
# corresponding BTS CSV header or the order used in the published ATCR.
DIRECTIVE_41 = Rules(41, (*FIVE, "section_511b"), False)


def rules(month: str) -> Rules:
    if "2023-01" <= month < "2027-01":
        return Rules(int(month[:4]) - 1986, FIVE, True)
    if "2027-01" <= month <= "2027-12":
        return DIRECTIVE_41
    raise ValueError("Unreviewed reporting rules")


def accepted(month: str) -> Rules:
    policy = rules(month)
    if not policy.export_reviewed:
        raise ValueError("Unreviewed reporting rules or export layout")
    return policy

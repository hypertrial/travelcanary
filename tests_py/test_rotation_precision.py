from decimal import Decimal
from fractions import Fraction
from shutil import copytree

import duckdb
import pytest

from scripts.rotation_precision import audit, cluster_se, exact_pair, standardized_keys


def test_exact_pair_and_cluster_se():
    assert exact_pair([(2, 1, 1, 1, 0, 1), (1, 2, 0, 1, 1, 1)]) == [
        Fraction(1, 4),
        Fraction(3, 4),
        Fraction(1, 2),
        Fraction(3, 4),
    ]
    assert cluster_se([(2, 1, 0), (2, 0, 1)], 1) == Decimal("0.25")
    assert cluster_se([(2, 1, 0)], 1) is None


def test_audit_rejects_changed_sign_and_material_error(tmp_path):
    left, right = tmp_path / "left" / "same", tmp_path / "right" / "same"
    left.mkdir(parents=True)
    right.mkdir(parents=True)
    db = duckdb.connect()
    for directory in (left, right):
        for name, query in {
            "observed": "select 2024 AS \"year\", 'AA' Reporting_Airline, 0.25 observed_date_cluster_se, 0.25 prior_date_cluster_se",
            "pairwise": "select 2024 AS \"year\", 'AA' carrier_a, 'BB' carrier_b, 0.25 observed_a, 0.5 observed_b, 0.25 counterfactual_a, 0.5 counterfactual_b",
            "standardized": "select 2024 AS \"year\", 'AA' Reporting_Airline, 0.25 observed_late_rate",
        }.items():
            for ext, options in (("csv", "format csv, header"), ("parquet", "format parquet")):
                db.execute(f"copy ({query}) to ? ({options})", [str(directory / f"schedule_{name}.{ext}")])
    exact = {
        "observed": {
            ("2024", "AA"): {
                "observed_date_cluster_se": Decimal("0.25"),
                "prior_date_cluster_se": Decimal("0.25"),
            }
        },
        "pairwise": {
            ("2024", "AA", "BB"): {
                "observed_a": Fraction(1, 4),
                "observed_b": Fraction(1, 2),
                "counterfactual_a": Fraction(1, 4),
                "counterfactual_b": Fraction(1, 2),
            }
        },
        "standardized": {("2024", "AA"): {}},
    }
    assert audit(db, left, right, exact)["pairwise"]["right:same/csv"]["differences"] == 0
    csv_path = right / "schedule_pairwise.csv"
    original = csv_path.read_text()
    csv_path.write_text(original.replace("0.25", "0.25000000000000006", 1))
    with pytest.raises(ValueError, match="CSV/parquet disagreement"):
        audit(db, left, right, exact)
    csv_path.write_text(original)
    exact["pairwise"][("2024", "AA", "BB")]["observed_a"] = Fraction(3, 4)
    with pytest.raises(ValueError, match="material error"):
        audit(db, left, right, exact)
    exact["pairwise"][("2024", "AA", "BB")]["observed_a"] = Fraction(1, 2) - Fraction(1, 10**14)
    exact["pairwise"][("2024", "AA", "BB")]["observed_b"] = Fraction(1, 2) - Fraction(2, 10**14)
    # Use values near the exact tie so the sign check, rather than the error limit, is exercised.
    # Separate paths avoid stale metadata when both Parquets share a timestamp.
    left, right = (
        copytree(
            d, d.parent / "tie", ignore=lambda *_: ["schedule_pairwise.csv", "schedule_pairwise.parquet"]
        )
        for d in (left, right)
    )
    for directory in (left, right):
        for ext, options in (("csv", "format csv, header"), ("parquet", "format parquet")):
            path = directory / f"schedule_pairwise.{ext}"
            db.execute(
                f"copy (select 2024 AS \"year\", 'AA' carrier_a, 'BB' carrier_b, 0.5 observed_a, 0.5 observed_b, 0.25 counterfactual_a, 0.5 counterfactual_b) to ? ({options})",
                [str(path)],
            )
    with pytest.raises(ValueError, match="sign or tie changed"):
        audit(db, left, right, exact)


def test_nonempty_standardized_support_and_missing_carrier():
    db = duckdb.connect()
    db.execute("""create table cells (year integer, month integer, Origin varchar, Dest varchar,
        weekday_class varchar, departure_window integer, airline varchar)""")
    db.execute("""insert into cells values
        (2024,1,'X','Y','weekday',0,'AA'), (2024,1,'X','Y','weekday',0,'BB'),
        (2024,1,'X','Z','weekday',0,'AA'), (2025,1,'X','Y','weekday',0,'CC'),
        (2025,1,'X','Z','weekday',0,'DD')""")
    assert standardized_keys(db) == {("2024", "AA"): {}, ("2024", "BB"): {}}

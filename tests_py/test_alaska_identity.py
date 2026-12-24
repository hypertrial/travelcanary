import csv
import json
import tempfile
import unittest
from pathlib import Path

from scripts.alaska_identity import adjudicate, run, sha256


class IdentityTest(unittest.TestCase):
    def test_adjudication_requires_independence_dates_keys_endpoints_and_agreement(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp).resolve()
            (data / "registry").write_text("registry")
            (data / "operation").write_text("operation")
            reg = {
                "path": "registry",
                "sha256": sha256(data / "registry"),
                "url": "https://example.org/reg",
                "family": "faa",
                "valid_from": "2026-01-01",
                "valid_through": "2026-01-31",
                "registration": "N1",
                "icao": "a",
            }
            op = {
                "path": "operation",
                "sha256": sha256(data / "operation"),
                "url": "https://example.org/op",
                "family": "airline",
                "independent_of": ["adsb", "bts", "registry"],
                "date": "2026-01-10",
                "flight": "1",
                "origin": "A",
                "destination": "B",
                "registration": "N1",
                "icao": "a",
            }
            claim = {"leg_id": "x", "registry": reg, "operation": op}
            flight = {
                "FlightDate": "2026-01-10",
                "flight": "1",
                "Origin": "A",
                "Dest": "B",
                "both_endpoints": "True",
            }

            def check():
                return adjudicate(data, "x", [("N1", "a")], [], flight, [claim])[0]

            self.assertEqual(check(), "confirmed")
            for family in (" ADS-B ", "BTS", "adsb.lol", "airline", "unknown"):
                reg["family"] = family
                self.assertEqual(check(), "unresolved")
            reg["family"] = "faa"
            for family in (" AdS-B ", "BTS", "adsb.lol", "registry", "  ", "FAA"):
                op["family"] = family
                self.assertEqual(check(), "unresolved")
            op["family"] = "airline"
            reg["registration"] = op["registration"] = " n1 "
            reg["icao"] = op["icao"] = " A "
            self.assertEqual(check(), "confirmed")
            reg["registration"] = op["registration"] = " "
            self.assertEqual(check(), "ambiguous")
            reg["registration"] = op["registration"] = "N1"
            reg["icao"] = op["icao"] = "a"
            op["family"] = "faa"
            self.assertEqual(check(), "unresolved")
            op["family"] = "airline"
            op["destination"] = "C"
            self.assertEqual(check(), "unresolved")
            op["destination"] = "B"
            reg["valid_through"] = "2026-01-09"
            self.assertEqual(check(), "unresolved")
            reg["valid_through"] = "2026-01-31"
            op["icao"] = "b"
            self.assertEqual(check(), "ambiguous")
            op["icao"] = "a"
            flight["both_endpoints"] = "False"
            self.assertEqual(check(), "unresolved")
            (data / "operation").write_text("changed")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                check()

    def test_inventory_preserves_conflicts_and_rejects_changed_witnesses(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / "data"

            def put(path, value):
                path = data / path
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(value))
                return path

            def table(path, fields, records):
                path = data / path
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("w", newline="") as f:
                    writer = csv.DictWriter(f, fieldnames=fields)
                    writer.writeheader()
                    writer.writerows(records)

            witness = {
                "case": {"case_id": "c", "leg_a": "a", "leg_b": "b"},
                "first": {"registration": "N1", "icao": "a", "origin": True, "sources": {"day": "hash"}},
                "first_record": {"leg_id": "a"},
                "second": {"registration": "N2", "icao": "b", "destination": True},
                "second_record": {"leg_id": "b"},
            }
            p = put("rotation-extended/evidence/witnesses.json", [witness])
            put("rotation-extended/evidence/sources.json", {"outputs": {"witnesses.json": sha256(p)}})
            put(
                "rotation-extended/replay/summary.json",
                {"status": "passed", "pairs": 1, "input_sha256": {"witnesses.json": sha256(p)}},
            )
            put("rotation-extended/registry/summary.json", {"snapshots": []})
            put("mainland-v1/review/summary.json", {"gate": {"population": 1}})
            table(
                "mainland-v1/review/review.csv", ["leg_id", "screen"], [{"leg_id": "a", "screen": "accepted"}]
            )
            table(
                "mainland-v1/routes/flights.csv",
                ["leg_id", "associated_registration", "associated_icao"],
                [{"leg_id": "a", "associated_registration": "N3", "associated_icao": "c"}],
            )
            table("mainland-v1/provider/300.csv", ["leg_id", "icao"], [])
            out = Path(tmp) / "out"
            summary = run(data, out)
            self.assertEqual(
                (
                    summary["certificate_legs"],
                    summary["unique_certificate_legs"],
                    summary["accepted_mainland"],
                ),
                (2, 2, 1),
            )
            self.assertEqual(summary["conflicting_legs"], 1)
            with (out / "identities.csv").open() as f:
                rows = {r["leg_id"]: r for r in csv.DictReader(f)}
            self.assertEqual(rows["a"]["identity_status"], "unresolved")
            self.assertEqual(
                json.loads(rows["a"]["certificate_assignments"])[0]["association"]["sources"], {"day": "hash"}
            )
            self.assertEqual(len(json.loads(rows["a"]["competing_assignments"])), 2)
            p.write_text("[]")
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                run(data, Path(tmp) / "bad")


if __name__ == "__main__":
    unittest.main()

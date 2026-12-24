import csv
import io
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.alaska_models import run as screen
from scripts.alaska_registry import acquire, digest, get_record, run


class RegistryTest(unittest.TestCase):
    def test_download_larger_than_declared_is_removed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "snapshot.db"
            release = {"url": "https://example.org/a", "size": 3, "sha256": "0" * 64, "date": "2026-01-01"}
            with patch("scripts.alaska_registry.urllib.request.urlopen", return_value=io.BytesIO(b"1234")):
                with self.assertRaisesRegex(ValueError, "exceeds published size"):
                    acquire(path, release)
            self.assertFalse(path.exists())
            self.assertFalse(path.with_suffix(".db.part").exists())

    def test_optional_serial_and_hex_address_when_present(self):
        with sqlite3.connect(":memory:") as db:
            db.executescript("""CREATE TABLE master(n_number TEXT, year_mfr TEXT, mfr_mdl_code TEXT, serial_number TEXT, mode_s_code_hex TEXT);
            CREATE TABLE acftref(code TEXT, mfr TEXT, model TEXT, series TEXT);
            INSERT INTO master VALUES('1AA','2000','a','serial','ABCDEF');
            INSERT INTO acftref VALUES('a','Maker','Model','');""")
            record = get_record(db, "N1AA")
            self.assertEqual(record["serial"], "serial")
            self.assertEqual(record["icao"], "abcdef")

    def test_snapshot_matches_and_missing_legs_and_changed_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp).resolve()
            sources = data / "alaska-v2/sources"
            identity = data / "alaska-v2/identity"
            sources.mkdir(parents=True)
            identity.mkdir()
            dbpath = sources / "aircraft-2026-04-21.db"
            with sqlite3.connect(dbpath) as db:
                db.executescript("""CREATE TABLE master(n_number TEXT, year_mfr TEXT, mfr_mdl_code TEXT);
                CREATE TABLE acftref(code TEXT, mfr TEXT, model TEXT, series TEXT);
                CREATE TABLE metadata(key TEXT, value TEXT);
                INSERT INTO master VALUES('1AA','2000','code');
                INSERT INTO acftref VALUES('code','Maker','Model','');
                INSERT INTO metadata VALUES('last_updated','2026-04-21T08:00:00+00:00');""")
            url = "https://github.com/FliteAxis/TrueHour/releases/download/data-2026-04-21/aircraft.db"
            release = {
                "tag_name": "data-2026-04-21",
                "html_url": url,
                "published_at": "2026-04-21T08:00:00Z",
                "assets": [
                    {
                        "name": "aircraft.db",
                        "state": "uploaded",
                        "digest": "sha256:" + digest(dbpath),
                        "size": dbpath.stat().st_size,
                        "browser_download_url": url,
                    }
                ],
            }
            (sources / "faa1.json").write_text(json.dumps([release]))
            fields = [
                "leg_id",
                "certificate_assignments",
                "mainland_record",
                "provider_records",
                "certificate_ids",
                "accepted_mainland",
            ]
            with (identity / "identities.csv").open("w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=fields)
                w.writeheader()
                for day in ("2026-04-21", "2026-04-22"):
                    w.writerow(
                        {
                            "leg_id": day,
                            "certificate_assignments": "[]",
                            "mainland_record": json.dumps(
                                {
                                    "FlightDate": day,
                                    "tail": "N1AA",
                                    "associated_registration": "N2BB",
                                    "associated_icao": "abcd12",
                                }
                            ),
                            "provider_records": json.dumps([{"registration": "N1AA", "icao": "abcd12"}]),
                            "certificate_ids": "[]",
                            "accepted_mainland": "True",
                        }
                    )
            summary = run(data, data / "out")
            self.assertEqual(summary["legs_by_snapshot_status"], {"incomplete": 1, "missing": 1})
            with (data / "out/comparisons.csv").open() as f:
                rows = list(csv.DictReader(f))
            records = json.loads(rows[0]["registry_records"])
            self.assertEqual(records["N1AA"]["manufacturer"], "Maker")
            self.assertIsNone(records["N1AA"]["serial"])
            self.assertIsNone(records["N1AA"]["icao"])
            self.assertIsNone(records["N2BB"])
            comparisons = json.loads(rows[0]["registry_comparisons"])
            self.assertEqual({c["manufacturer_model"] for c in comparisons}, {"same", "unavailable"})
            self.assertEqual(json.loads(rows[0]["observed_icao"]), ["abcd12"])
            with self.assertRaises(FileExistsError):
                run(data, data / "out")
            with sqlite3.connect(dbpath) as db:
                db.execute("UPDATE metadata SET value='not-a-date' WHERE key='last_updated'")
            release["assets"][0]["digest"] = "sha256:" + digest(dbpath)
            (sources / "faa1.json").write_text(json.dumps([release]))
            with self.assertRaisesRegex(ValueError, "invalid snapshot metadata date"):
                run(data, data / "bad-date")
            with sqlite3.connect(dbpath) as db:
                db.execute("UPDATE metadata SET value='2026-04-21T23:30:00-04:00'")
            release["assets"][0]["digest"] = "sha256:" + digest(dbpath)
            (sources / "faa1.json").write_text(json.dumps([release]))
            with self.assertRaisesRegex(ValueError, "invalid snapshot metadata date"):
                screen(data, [{"FlightDate": "2026-04-21"}], data / "bad-screen")
            dbpath.write_bytes(dbpath.read_bytes() + b"x")
            with self.assertRaisesRegex(ValueError, "unverified snapshot"):
                run(data, data / "bad")


if __name__ == "__main__":
    unittest.main()

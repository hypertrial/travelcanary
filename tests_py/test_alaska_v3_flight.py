import csv
import json

import pytest

from scripts.alaska_v3_flight import digest, run


def csv_file(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


@pytest.fixture
def data(tmp_path):
    root = tmp_path / "data"
    base = root / "alaska-v2/review-01"
    identity = {
        "leg_id": "2026-04_1",
        "certificate_assignments": "[]",
        "mainland_record": json.dumps(
            {"FlightDate": "2026-04-21", "flight": "1", "Origin": "AAA", "Dest": "BBB"}
        ),
        "competing_assignments": json.dumps([["N1HA", "aaa"]]),
    }
    csv_file(base / "identity/identities.csv", [identity])
    csv_file(
        base / "april/flights.csv",
        [{"leg_id": "2026-04_2", "FlightDate": "2026-04-22", "flight": "2", "Origin": "BBB", "Dest": "AAA"}],
    )
    csv_file(base / "fixed-2026-04-21/models.csv", [{"leg_id": "2026-04_2", "both_listed": "True"}])
    (base / "summary.json").write_text(
        json.dumps(
            {"unique_legs": 1, "adjacent": [["N1HA", "aaa"]], "fixed": {"2026-04-21": {"both_listed": 1}}}
        )
    )
    files = ["identity/identities.csv", "april/flights.csv", "fixed-2026-04-21/models.csv", "summary.json"]
    (base / "manifest.json").write_text(json.dumps({"files": {p: digest(base / p) for p in files}}))
    (root / "alaska-v3").mkdir()
    (root / "alaska-v3/protocol.json").write_text(
        json.dumps({"review_sha256": digest(base / "manifest.json")})
    )
    return root


def test_inventory_and_blinding(data, tmp_path):
    out = tmp_path / "output"
    summary = run(data, out)
    assert summary["inventory_legs"] == 1
    assert summary["additional_priority_legs"] == 1
    with (out / "rows.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert [r["priority"] for r in rows] == ["adjacent_identity", "dual_candidate"]
    assert all(r["status"] == "unresolved" for r in rows)
    assert "N1HA" not in (out / "rows.csv").read_text()
    assert "UNSENT" in (out / "records-request-draft.txt").read_text()
    with pytest.raises(FileExistsError):
        run(data, out)


def test_changed_baseline_fails_closed(data, tmp_path):
    (data / "alaska-v2/review-01/identity/identities.csv").write_text("changed")
    with pytest.raises(ValueError, match="digest mismatch"):
        run(data, tmp_path / "output")
    assert not (tmp_path / "output").exists()


def test_manifest_lock_fails_closed(data, tmp_path):
    (data / "alaska-v2/review-01/manifest.json").write_text("{}")
    with pytest.raises(ValueError, match="locked protocol"):
        run(data, tmp_path / "output")


def test_review_and_coverage_gate(data, tmp_path):
    claims = data / "claims.json"
    claim = {
        "leg_id": "2026-04_1",
        "reviews": [
            {
                "reviewer": "A",
                "attests_independent_review": True,
                "attests_source_transcription_and_independence": True,
            }
        ],
    }
    claims.write_text(json.dumps([claim]))
    with pytest.raises(ValueError, match="two distinct"):
        run(data, tmp_path / "one-review", claims)
    claim["reviews"].append(dict(claim["reviews"][0], reviewer="B"))
    claims.write_text(json.dumps([claim]))
    out = tmp_path / "two-reviews"
    summary = run(data, out, claims)
    assert summary["status_counts"] == {"unresolved": 2}
    with (out / "rows.csv").open() as f:
        row = next(csv.DictReader(f))
    assert "complete_utc_coverage_not_established" in row["gaps"]


def test_complete_coverage_requires_all_days():
    from scripts.alaska_v3_flight import complete_coverage

    flight = {
        "takeoff": "1776814200",
        "landing": "1776821400",
        "exclusion": "eligible",
        "both_endpoints": "True",
        "utc_days_required": "0421,0422",
        "utc_days_available": "0421,0422",
        "utc_days_incomplete_or_missing": "",
    }
    assert complete_coverage(flight)
    flight["utc_days_available"] = "0421"
    assert not complete_coverage(flight)
    flight["utc_days_available"] = "0421,0422"
    flight["utc_days_incomplete_or_missing"] = "0422"
    assert not complete_coverage(flight)


def test_priority_adjudication_uses_observed_association(data, tmp_path):
    from datetime import UTC, datetime

    base = data / "alaska-v2/review-01"
    flight_path = base / "april/flights.csv"
    start = int(datetime(2026, 4, 22, 10, tzinfo=UTC).timestamp())
    csv_file(
        flight_path,
        [
            {
                "leg_id": "2026-04_2",
                "FlightDate": "2026-04-22",
                "flight": "2",
                "Origin": "BBB",
                "Dest": "AAA",
                "takeoff": str(start),
                "landing": str(start + 3600),
                "exclusion": "eligible",
                "both_endpoints": "True",
                "utc_days_required": "0422",
                "utc_days_available": "0422",
                "utc_days_incomplete_or_missing": "",
                "associated_registration": "N1HA",
                "associated_icao": "aaa",
            }
        ],
    )
    manifest_path = base / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["files"]["april/flights.csv"] = digest(flight_path)
    manifest_path.write_text(json.dumps(manifest))
    (data / "alaska-v3/protocol.json").write_text(json.dumps({"review_sha256": digest(manifest_path)}))
    registry = data / "registry.txt"
    operation = data / "operation.txt"
    registry.write_text("registry")
    operation.write_text("operational")

    def source(path, family):
        return {
            "path": path.name,
            "sha256": digest(path),
            "url": f"https://example.com/{path.name}",
            "family": family,
            "registration": "N1HA",
            "icao": "aaa",
        }

    claim = {
        "leg_id": "2026-04_2",
        "registry": dict(source(registry, "FAA"), valid_from="2026-04-01", valid_through="2026-04-30"),
        "operation": dict(
            source(operation, "airport"),
            date="2026-04-22",
            flight="2",
            origin="BBB",
            destination="AAA",
            independent_of=["adsb", "bts", "registry"],
        ),
        "reviews": [
            dict(
                reviewer=name,
                attests_independent_review=True,
                attests_source_transcription_and_independence=True,
            )
            for name in ("A", "B")
        ],
    }
    claims = data / "claims.json"
    claims.write_text(json.dumps([claim]))
    out = tmp_path / "positive"
    summary = run(data, out, claims)
    with (out / "rows.csv").open() as f:
        rows = {r["leg_id"]: r for r in csv.DictReader(f)}
    assert rows["2026-04_2"]["status"] == "confirmed"
    assert summary["status_counts"]["confirmed"] == 1
    assert "N1HA" not in (out / "rows.csv").read_text()
    claim["operation"]["registration"] = "N2HA"
    claims.write_text(json.dumps([claim]))
    other = tmp_path / "disagreement"
    run(data, other, claims)
    with (other / "rows.csv").open() as f:
        assert {r["leg_id"]: r for r in csv.DictReader(f)}["2026-04_2"]["status"] == "ambiguous"


def test_mainland_rescan_chain(data, monkeypatch):
    from datetime import UTC, datetime

    import scripts.mainland_rescan as rescan
    from scripts.alaska_v3_flight import mainland_coverage

    base = data / "mainland-v1"
    start = int(datetime(2026, 1, 19, 10, tzinfo=UTC).timestamp())
    row = {
        "leg_id": "2026-01_1",
        "takeoff": str(start),
        "landing": str(start + 3600),
        "exclusion": "eligible",
        "both_endpoints": "True",
        "available_days": "0119",
    }
    csv_file(base / "review/review.csv", [{"leg_id": row["leg_id"], "screen": "accepted"}])
    csv_file(base / "routes/flights.csv", [row])
    receipt = data / "rotation-extended/raw/0119/receipt.json"
    receipt.parent.mkdir(parents=True)
    receipt.write_text(
        json.dumps({"day": "0119", "release": "https://example.com/tag", "trace_count": 3, "selected": []})
    )
    protocol = base / "protocol.json"
    protocol.write_text(
        json.dumps({"dates": ["0119"], "sha256": {str(receipt.relative_to(data)): digest(receipt)}})
    )
    monkeypatch.setattr(rescan, "PROTOCOL_SHA256", digest(protocol))
    scan = base / "rescans/0119.json"
    scan.parent.mkdir()
    scan.write_text(
        json.dumps(
            {
                "day": "0119",
                "tag": "tag",
                "receipt": digest(receipt),
                "traces": 3,
                "selected": 0,
                "gaps": [],
                "complete": True,
            }
        )
    )
    files = ["review/review.csv", "routes/flights.csv", "protocol.json", "rescans/0119.json"]
    manifest = base / "review/manifest.json"
    manifest.write_text(json.dumps({"files": {name: digest(base / name) for name in files}}))
    pins = {"inputs": digest(manifest)}
    provenance = {}
    assert mainland_coverage(data, pins, row["leg_id"], row, provenance)
    assert provenance["mainland-v1/rescans/0119.json"] == digest(scan)
    scan.write_text("{}")
    assert not mainland_coverage(data, pins, row["leg_id"], row, {})

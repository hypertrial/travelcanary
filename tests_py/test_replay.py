import json
from copy import deepcopy

import pytest
from test_models import row

from aviation import analysis, verify
from aviation.archive import FIELDS


def evidence():
    r = row()
    return verify.seal(
        {
            "version": "aviation/evidence-v1",
            "input": r,
            "assumptions": verify.ASSUMPTIONS,
            "proof": verify.identity(),
            "peers": [{k: r[k] for k in ("carrier", *FIELDS)}],
            "reliability": analysis.reliability(r, [r]),
            "flightInput": None,
            "flight": analysis.reconcile(r, None),
            "models": verify.evaluate([r])[0],
        }
    )


def write(path, value):
    path.write_text(json.dumps(value))
    return path


def test_offline_replay_and_digest_tampering(tmp_path):
    original = evidence()
    path = write(tmp_path / "evidence.json", original)
    assert verify.replay([path]) == 1
    original["input"]["on_time"] -= 1
    write(path, original)
    with pytest.raises(ValueError, match="integrity"):
        verify.replay([path])


def test_resealed_false_verdict_and_query_rejected(tmp_path):
    item = evidence()
    del item["digest"]
    item["models"]["counts"]["status"] = "UNSAT"
    path = write(tmp_path / "changed.json", verify.seal(item))
    with pytest.raises(ValueError, match="Recomputed"):
        verify.replay([path])
    item["models"] = verify.evaluate([item["input"]])[0]
    item["models"]["counts"]["smtlib"] += "\n(exit)"
    write(path, verify.seal(item))
    with pytest.raises(ValueError, match="Recomputed"):
        verify.replay([path])


def test_resealed_interpretation_change_is_rejected(tmp_path):
    item = evidence()
    del item["digest"]
    item["assumptions"] = deepcopy(item["assumptions"]) + ["Invented assumption"]
    path = write(tmp_path / "changed.json", verify.seal(item))
    with pytest.raises(ValueError, match="interpretation"):
        verify.replay([path])


def test_missing_checker_does_not_replay_as_proof(tmp_path, monkeypatch):
    path = write(tmp_path / "evidence.json", evidence())
    monkeypatch.setattr(verify, "lean_batch", lambda queries: ["ERROR"] * len(queries))
    with pytest.raises(ValueError):
        verify.replay([path])


@pytest.mark.parametrize("field", ["proof", "reliability", "flight", "peers"])
def test_resealed_unsupported_claims_rejected(tmp_path, field):
    item = evidence()
    del item["digest"]
    item[field] = (
        {"policy": "delay-v1"} if field == "proof" else [] if field == "peers" else {"status": "SAT"}
    )
    path = write(tmp_path / "changed.json", verify.seal(item))
    with pytest.raises(ValueError):
        verify.replay([path])


def test_kit_peer_set_matches_its_records(tmp_path):
    item = evidence()
    path = write(tmp_path / "item.json", item)
    assert verify.replay([path], complete=True) == 1
    del item["digest"]
    item["peers"].append({**item["peers"][0], "carrier": "INVENTED AIR"})
    item["reliability"] = analysis.reliability(item["input"], item["peers"])
    write(path, verify.seal(item))
    with pytest.raises(ValueError, match="complete evidence"):
        verify.replay([path], complete=True)


def test_directory_replay_requires_other_carriers(tmp_path, monkeypatch):
    import sys

    from aviation import cli

    item = evidence()
    del item["digest"]
    item["peers"].append({**item["peers"][0], "carrier": "OTHER AIR"})
    item["reliability"] = analysis.reliability(item["input"], item["peers"])
    path = write(tmp_path / "carrier.json", verify.seal(item))
    monkeypatch.setattr(sys, "argv", ["travelcanary", "replay", str(path)])
    assert cli.main() == 0
    monkeypatch.setattr(sys, "argv", ["travelcanary", "replay", str(tmp_path)])
    with pytest.raises(ValueError, match="complete evidence"):
        cli.main()

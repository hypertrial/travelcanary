from types import SimpleNamespace

from aviation.study import archive_index


def test_manifest_includes_checked_archives_without_any_flags():
    evidence = dict(
        sha="a" * 64,
        origin="download",
        url="https://www.transtats.bts.gov/sample.zip",
        received="2026-12-01T00:00:00Z",
    )
    store = SimpleNamespace(
        editions=lambda month, kind: [evidence] if (month, kind) == ("2026-06", "flights") else []
    )
    assert archive_index(
        store, [dict(month="2026-06", flights="available"), dict(month="2026-07", flights="missing")]
    ) == [
        dict(
            month="2026-06",
            sha256=evidence["sha"],
            origin="download",
            url=evidence["url"],
            retrieved=evidence["received"],
        )
    ]

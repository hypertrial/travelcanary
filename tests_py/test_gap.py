from aviation.archive import Store
from aviation.gap import reason


def test_public_gap_codes_exclude_logs_and_expired_failures(tmp_path):
    with Store(tmp_path) as store:
        since = "2026-01-01T00:00:00Z"
        store.db.executemany(
            "insert into attempts values (?,?,?,?,?)",
            [
                ("2025-01", "report", "2025-12-01T00:00:00Z", "HTTP 403", ""),
                ("2025-01", "flights", since, "download failed", "private detail"),
            ],
        )
        assert reason(store, since) == "bts-unavailable"
        store.db.execute("update attempts set checked=?", (since,))
        assert reason(store, since) == "dot-denied"
        store.set("unsupported", "2027-01")
        assert reason(store, since) == "unsupported"

from scripts.rotation_cutover import scope, suffix


def test_suffix_keeps_missing_and_other_distinct():
    assert [suffix(x) for x in (None, "", "N486AS", "N486HA", "N123XX")] == [
        "missing",
        "missing",
        "AS",
        "HA",
        "other",
    ]


def test_scope_covers_interisland_one_endpoint_and_other():
    assert scope("HNL", "OGG") == "interisland"
    assert scope("HNL", "SEA") == "one_island"
    assert scope("SEA", "HNL") == "one_island"
    assert scope("SEA", "PDX") == "other"
    assert scope("HNL", "HNL") == "other"


def test_original_csv_counts_all_carriers_and_statuses(tmp_path):
    import zipfile

    from scripts.rotation_cutover import source_counts

    source = tmp_path / "bts.zip"
    with zipfile.ZipFile(source, "w") as archive:
        archive.writestr(
            "records.csv",
            "FlightDate,Reporting_Airline,Origin,Dest,Tail_Number,Cancelled\n"
            "2026-04-21,AS,HNL,OGG,N486AS,0\n"
            "2026-04-22,AS,HNL,OGG,N486HA,1\n"
            "2026-04-22,WN,HNL,OGG,N123WN,0\n"
            "2026-04-23,AS,HNL,OGG,N486HA,0\n",
        )
    counts = source_counts(source)
    assert sum(counts.values()) == 3
    assert counts["2026-04-22", "AS", "HNL", "OGG", "HA"] == 1
    assert counts["2026-04-22", "WN", "HNL", "OGG", "other"] == 1

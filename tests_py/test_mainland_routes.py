from scripts.mainland_routes import airport_regions, summarize


def row(day, origin, dest, status, both=False, exclusion="eligible"):
    return dict(
        FlightDate=day, Origin=origin, Dest=dest, status=status, both_endpoints=both, exclusion=exclusion
    )


def test_directed_matched_routes_and_conservative_bounds():
    rows = [
        row("2026-04-21", "HNL", "SEA", "suffix", True),
        row("2026-04-21", "HNL", "SEA", "unresolved"),
        row("2026-04-22", "HNL", "SEA", "suffix"),
        row("2026-04-22", "HNL", "SEA", "excluded", exclusion="air_time_invalid"),
        row("2026-04-22", "SEA", "HNL", "same"),
    ]
    result = summarize(rows)
    assert len(result["matched_directed_routes"]) == 1
    route = result["matched_directed_routes"][0]
    assert route["before"]["conditional_suffix_fraction_bounds"] == [0.5, 1.0]
    assert route["after"]["conditional_suffix_fraction_bounds"] == [0.0, 1.0]
    assert route["after"]["suffix_one_endpoint"] == 1
    assert route["after"]["exclusions"]["air_time_invalid"] == 1
    assert result["periods"]["after"]["records"] == 3


def test_regions_exclude_alaska_and_territories(tmp_path):
    path = tmp_path / "airports.csv"
    path.write_text(
        "iata,country,subd\nHNL,US,Hawaii\nSEA,US,Washington\nDCA,US,District of Columbia\nANC,US,Alaska\nSJU,US,Puerto Rico\nDJT,US,Florida\n"
    )
    result = airport_regions(path)
    assert result["HNL"] == "HI"
    assert result["SEA"] == result["DCA"] == result["PBI"] == "mainland"
    assert result["ANC"] == result["SJU"] == "other"

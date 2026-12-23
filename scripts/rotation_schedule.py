"""Exploratory matched schedule comparison; inputs are the typed BTS `legs` view."""

from pathlib import Path


# A three-hour local departure band avoids conflating the morning and evening banks.
def run(db, out: Path):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    db.execute("""
        CREATE OR REPLACE TEMP TABLE schedule_legs AS
        SELECT FlightDate, Reporting_Airline, Origin, Dest,
            year(FlightDate)::INTEGER AS year, month(FlightDate)::INTEGER AS month,
            CASE WHEN dayofweek(FlightDate) IN (0, 6) THEN 'weekend' ELSE 'weekday' END AS weekday_class,
            (floor(CRSDepTime / 100 / 3) * 3)::INTEGER AS departure_window,
            CRSElapsedTime, DepDelay, ActualElapsedTime, ArrDelay, TaxiOut, TaxiIn, AirTime
        FROM legs
        WHERE FlightDate IS NOT NULL AND Reporting_Airline IS NOT NULL AND Origin IS NOT NULL
            AND Dest IS NOT NULL AND CRSDepTime BETWEEN 0 AND 2359 AND CRSDepTime % 100 < 60
            AND CRSElapsedTime > 0 AND Cancelled = 0 AND Diverted = 0
            AND DepDelay IS NOT NULL AND ActualElapsedTime > 0 AND ArrDelay IS NOT NULL
    """)
    db.execute("""
        CREATE OR REPLACE TEMP TABLE schedule_cells AS
        SELECT Reporting_Airline, Origin, Dest, year, month, weekday_class, departure_window,
            count(*) AS n, median(CRSElapsedTime) AS median_minutes,
            quantile_cont(CRSElapsedTime, 0.1) AS p10_minutes,
            quantile_cont(CRSElapsedTime, 0.9) AS p90_minutes,
            median(ActualElapsedTime) AS actual_median_minutes,
            avg(TaxiOut + TaxiIn) AS taxi_minutes, avg(AirTime) AS air_minutes
        FROM schedule_legs GROUP BY ALL
    """)
    # Aggregate duration frequencies before forming the peer distribution to avoid a flight-level self join.
    db.execute("""
        CREATE OR REPLACE TEMP TABLE schedule_peer AS
        WITH histogram AS (
            SELECT Reporting_Airline, Origin, Dest, year, month, weekday_class, departure_window,
                   CRSElapsedTime, count(*) AS n
            FROM schedule_legs GROUP BY ALL
        ), peer_hist AS (
            SELECT c.Reporting_Airline, c.Origin, c.Dest, c.year, c.month, c.weekday_class,
                   c.departure_window, h.CRSElapsedTime, sum(h.n) AS n
            FROM schedule_cells c JOIN histogram h
              ON c.Origin=h.Origin AND c.Dest=h.Dest AND c.year=h.year AND c.month=h.month
             AND c.weekday_class=h.weekday_class AND c.departure_window=h.departure_window
             AND c.Reporting_Airline<>h.Reporting_Airline
            GROUP BY ALL
        ), positions AS (
            SELECT *, sum(n) OVER w AS cumulative, sum(n) OVER p AS total
            FROM peer_hist
            WINDOW p AS (PARTITION BY Reporting_Airline, Origin, Dest, year, month, weekday_class, departure_window),
              w AS (PARTITION BY Reporting_Airline, Origin, Dest, year, month, weekday_class, departure_window
                    ORDER BY CRSElapsedTime ROWS UNBOUNDED PRECEDING)
        )
        SELECT Reporting_Airline, Origin, Dest, year, month, weekday_class, departure_window,
               max(total) AS peer_n,
               (min(CASE WHEN cumulative >= floor((total + 1) / 2) THEN CRSElapsedTime END)
                + min(CASE WHEN cumulative >= floor((total + 2) / 2) THEN CRSElapsedTime END)) / 2.0
                 AS peer_median_minutes
        FROM positions GROUP BY ALL
    """)
    db.execute("""
        CREATE OR REPLACE TEMP TABLE schedule_benchmarks AS
        SELECT c.Reporting_Airline, c.Origin, c.Dest, c.year, c.month, c.weekday_class, c.departure_window,
            c.n AS current_n, c.median_minutes AS current_median_minutes,
            c.taxi_minutes AS current_taxi_minutes, c.air_minutes AS current_air_minutes,
            p.n AS prior_n, p.median_minutes AS prior_median_minutes,
            p.p10_minutes AS prior_p10_minutes, p.p90_minutes AS prior_p90_minutes,
            p.actual_median_minutes AS prior_actual_median_minutes,
            c.actual_median_minutes AS current_actual_median_minutes,
            p.taxi_minutes AS prior_taxi_minutes, p.air_minutes AS prior_air_minutes,
            peer.peer_n, peer.peer_median_minutes
        FROM schedule_cells c LEFT JOIN schedule_cells p
          ON c.Reporting_Airline=p.Reporting_Airline AND c.Origin=p.Origin AND c.Dest=p.Dest
         AND c.year=p.year+1 AND c.month=p.month AND c.weekday_class=p.weekday_class
         AND c.departure_window=p.departure_window
        LEFT JOIN schedule_peer peer ON c.Reporting_Airline=peer.Reporting_Airline
         AND c.Origin=peer.Origin AND c.Dest=peer.Dest AND c.year=peer.year AND c.month=peer.month
         AND c.weekday_class=peer.weekday_class AND c.departure_window=peer.departure_window
    """)
    db.execute("""
        CREATE OR REPLACE TEMP TABLE schedule_matched AS
        SELECT l.*, b.prior_n, b.prior_median_minutes, b.prior_p10_minutes, b.prior_p90_minutes,
            b.peer_median_minutes, (l.ArrDelay >= 15)::INTEGER AS observed_late,
            -- Integer-minute inputs imply all three quantiles are exact tenths.
            -- Round away binary interpolation noise before applying the inclusive threshold.
            (10::BIGINT * (l.DepDelay::BIGINT + l.ActualElapsedTime) >= round(10 * b.prior_median_minutes)::BIGINT + 150)::INTEGER AS prior_median_late,
            (10::BIGINT * (l.DepDelay::BIGINT + l.ActualElapsedTime) >= round(10 * b.prior_p10_minutes)::BIGINT + 150)::INTEGER AS prior_p10_late,
            (10::BIGINT * (l.DepDelay::BIGINT + l.ActualElapsedTime) >= round(10 * b.prior_p90_minutes)::BIGINT + 150)::INTEGER AS prior_p90_late,
            (l.DepDelay + l.ActualElapsedTime - b.peer_median_minutes >= 15)::INTEGER AS peer_late
        FROM schedule_legs l JOIN schedule_benchmarks b
          USING (Reporting_Airline, Origin, Dest, year, month, weekday_class, departure_window)
        WHERE b.prior_n IS NOT NULL
    """)
    # Within each year use only strata represented by every carrier with matched observations.
    db.execute("""
        CREATE OR REPLACE TEMP TABLE schedule_standardized AS
        WITH counts AS (SELECT year, count(DISTINCT Reporting_Airline) AS carriers FROM schedule_matched GROUP BY year),
        common AS (
            SELECT m.year, m.Origin, m.Dest, m.month, m.weekday_class, m.departure_window, count(*) AS weight
            FROM schedule_matched m JOIN counts c ON m.year=c.year
            GROUP BY m.year, m.Origin, m.Dest, m.month, m.weekday_class, m.departure_window, c.carriers
            HAVING count(DISTINCT m.Reporting_Airline) = c.carriers
        ), cells AS (
            SELECT year, Origin, Dest, month, weekday_class, departure_window, Reporting_Airline,
                count(*) AS n, avg(observed_late) AS observed_late_rate,
                avg(prior_median_late) AS prior_median_late_rate,
                avg(prior_p10_late) AS prior_p10_late_rate, avg(prior_p90_late) AS prior_p90_late_rate
            FROM schedule_matched GROUP BY ALL
        ), rates AS (
            SELECT c.year, c.Reporting_Airline, sum(c.n) AS common_flights, sum(w.weight) AS weight_total,
                sum(c.observed_late_rate*w.weight)/sum(w.weight) AS observed_late_rate,
                sum(c.prior_median_late_rate*w.weight)/sum(w.weight) AS prior_median_late_rate,
                sum(c.prior_p10_late_rate*w.weight)/sum(w.weight) AS prior_p10_late_rate,
                sum(c.prior_p90_late_rate*w.weight)/sum(w.weight) AS prior_p90_late_rate
            FROM cells c JOIN common w USING (year, Origin, Dest, month, weekday_class, departure_window)
            GROUP BY c.year, c.Reporting_Airline
        ) SELECT *, rank() OVER (PARTITION BY year ORDER BY observed_late_rate) AS observed_rank,
            rank() OVER (PARTITION BY year ORDER BY prior_median_late_rate) AS prior_median_rank FROM rates
    """)
    db.execute("""
        CREATE OR REPLACE TEMP TABLE schedule_pairwise AS
        WITH cells AS (
            SELECT year, Origin, Dest, month, weekday_class, departure_window, Reporting_Airline,
                count(*) AS n, avg(observed_late) AS observed,
                avg(prior_median_late) AS counterfactual
            FROM schedule_matched GROUP BY ALL
        ), pairs AS (
            SELECT a.year, a.Reporting_Airline AS carrier_a, b.Reporting_Airline AS carrier_b,
                a.n AS n_a, b.n AS n_b, a.n + b.n AS weight,
                a.observed AS observed_a, b.observed AS observed_b,
                a.counterfactual AS counterfactual_a, b.counterfactual AS counterfactual_b
            FROM cells a JOIN cells b ON a.year=b.year AND a.Origin=b.Origin AND a.Dest=b.Dest
                AND a.month=b.month AND a.weekday_class=b.weekday_class
                AND a.departure_window=b.departure_window AND a.Reporting_Airline < b.Reporting_Airline
        ) SELECT year, carrier_a, carrier_b, count(*) AS common_strata,
            sum(n_a) AS flights_a, sum(n_b) AS flights_b,
            sum(observed_a*weight)/sum(weight) AS observed_a,
            sum(observed_b*weight)/sum(weight) AS observed_b,
            sum(counterfactual_a*weight)/sum(weight) AS counterfactual_a,
            sum(counterfactual_b*weight)/sum(weight) AS counterfactual_b
        FROM pairs GROUP BY ALL
    """)
    db.execute("""
        CREATE OR REPLACE TEMP TABLE schedule_observed AS
        WITH rates AS (
            SELECT year, Reporting_Airline, count(*) AS flights, avg(observed_late) AS observed_late_rate,
                avg(prior_median_late) AS prior_median_late_rate, avg(prior_p10_late) AS prior_p10_late_rate,
                avg(prior_p90_late) AS prior_p90_late_rate, avg(peer_late) AS peer_late_rate,
                count(peer_late) AS peer_flights
            FROM schedule_matched GROUP BY ALL
        ), daily AS (
            SELECT year, Reporting_Airline, FlightDate, count(*) AS n,
                sum(observed_late) AS observed_late, sum(prior_median_late) AS prior_late
            FROM schedule_matched GROUP BY ALL
        ), uncertainty AS (
            SELECT d.year, d.Reporting_Airline, count(*) AS dates,
                CASE WHEN count(*) > 1 THEN sqrt(count(*)::DOUBLE / (count(*) - 1)
                    * sum(power(d.observed_late - r.observed_late_rate*d.n, 2))) / r.flights END AS observed_date_cluster_se,
                CASE WHEN count(*) > 1 THEN sqrt(count(*)::DOUBLE / (count(*) - 1)
                    * sum(power(d.prior_late - r.prior_median_late_rate*d.n, 2))) / r.flights END AS prior_date_cluster_se
            FROM daily d JOIN rates r USING (year, Reporting_Airline)
            GROUP BY d.year, d.Reporting_Airline, r.flights
        ) SELECT rates.*, u.dates, u.observed_date_cluster_se, u.prior_date_cluster_se,
            rank() OVER (PARTITION BY rates.year ORDER BY observed_late_rate) AS observed_rank,
            rank() OVER (PARTITION BY rates.year ORDER BY prior_median_late_rate) AS prior_median_rank
        FROM rates JOIN uncertainty u USING (year, Reporting_Airline)
    """)
    for name in ("schedule_benchmarks", "schedule_observed", "schedule_standardized", "schedule_pairwise"):
        for extension, options in (("parquet", "FORMAT PARQUET"), ("csv", "FORMAT CSV, HEADER")):
            db.execute(
                f"COPY (SELECT * FROM {name} ORDER BY ALL) TO ? ({options})",
                [str(out / f"{name}.{extension}")],
            )
    eligible, matched = db.execute(
        "SELECT (SELECT count(*) FROM schedule_legs), (SELECT count(*) FROM schedule_matched)"
    ).fetchone()
    return {
        "eligible_flights": eligible,
        "matched_flights": matched,
        "unmatched_flights": eligible - matched,
        "standardized_carrier_years": db.execute("SELECT count(*) FROM schedule_standardized").fetchone()[0],
        "method": "completed flights with valid delay inputs; previous-year matched schedule; common-support pooled flight weights; descriptive, not causal",
        "uncertainty": "date-cluster standard errors for matched crude rates; standardized uncertainty not estimated; p10 and p90 are sensitivity scenarios",
    }

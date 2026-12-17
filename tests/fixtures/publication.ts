import type { Publication, Row } from "../../src/lib/contract";
const hash = "a".repeat(64);
const row = (
  month: string,
  carrier: string,
  verdict: Row["checks"]["counts"],
  gap: number,
): Row => ({
  month,
  carrier,
  scheduled: 100,
  on_time: 70,
  cancelled: 5,
  diverted: 5,
  causes: [20 - gap, 0, 0, 0, 0],
  causePcts: ["20.00", "0.00", "0.00", "0.00", "0.00"],
  impliedLate: 20,
  causeSum: 20 - gap,
  gap,
  checks: { counts: verdict, wide: verdict, percentages: "SAT" },
  source: "baseline",
  url: "https://www.transportation.gov/report.pdf#page=2",
  page: 2,
  sha256: hash,
  evidence: `/api/aviation/v1/assets/${hash}.json`,
  flightStatus: "UNAVAILABLE",
  reliability: "UNKNOWN",
  revisions: 0,
});
export const publication: Publication = {
  version: "aviation/v1",
  generatedAt: "2026-12-15T12:00:00Z",
  revision: "fixture",
  kit: `/api/aviation/v1/assets/${hash}.zip`,
  rows: [
    row("2026-01", "ALPHA AIRLINES", "SAT", 0),
    row("2026-01", "BRAVO AIRLINES", "UNSAT", 8),
    row("2026-02", "BRAVO AIRLINES", "UNSAT", 10),
  ],
  coverage: [
    { month: "2026-01", report: "baseline", flights: "missing", note: "" },
    { month: "2026-02", report: "baseline", flights: "missing", note: "" },
    {
      month: "2026-03",
      report: "missing",
      flights: "missing",
      note: "Download unavailable",
    },
  ],
};

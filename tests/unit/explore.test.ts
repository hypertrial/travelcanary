import { describe, expect, it } from "vitest";
import {
  csvCell,
  matchesFlight,
  resultPage,
  flightLink,
} from "../../src/lib/explore";
import type { Flagged, MonthRow } from "../../src/lib/v2";
const f = {
  date: "2026-06-01",
  carrier: "WN",
  flight: "247",
  origin: "LAS",
  destination: "SNA",
  issues: ["cause_minutes_zero"],
} as Flagged;
const row = {
  carrier: "SOUTHWEST AIRLINES",
  flightStatus: "UNKNOWN",
  source: "report",
} as MonthRow;
const empty = {
  q: "",
  rule: "",
  carrier: "",
  month: "",
  origin: "",
  destination: "",
  date: "",
  flight: "",
  verification: "",
  source: "",
};
describe("flight search", () => {
  it("matches combined and spaced flight numbers and routes", () => {
    for (const q of ["WN247", "WN 247", "LAS-SNA", "southwest", "2026-06-01"])
      expect(matchesFlight(f, row, { ...empty, q })).toBe(true);
    expect(matchesFlight(f, row, { ...empty, q: "WN 24" })).toBe(false);
  });
  it("combines filters without mixing populations", () => {
    expect(
      matchesFlight(f, row, {
        ...empty,
        month: "2026-06",
        origin: "LAS",
        verification: "UNKNOWN",
      }),
    ).toBe(true);
    expect(matchesFlight(f, row, { ...empty, month: "2026-05" })).toBe(false);
    expect(
      matchesFlight(f, row, { ...empty, source: "missing" }, "available"),
    ).toBe(false);
  });
  it("escapes CSV and spreadsheet formulas", () => {
    expect(csvCell('=1,"x"')).toBe('"\'=1,""x"""');
  });
});

describe("shared result navigation", () => {
  it("bounds and rounds page numbers", () => {
    expect(resultPage("2.9", 31)).toBe(2);
    expect(resultPage("999", 31)).toBe(3);
    expect(resultPage("-3", 31)).toBe(0);
    expect(resultPage("Infinity", 31)).toBe(0);
  });
  it("preserves search and selected record for permanent links", () => {
    const flight = { ...f, recordId: "abc" };
    const url = flightLink(
      flight,
      new URLSearchParams("q=WN247&page=2"),
      "edition",
    );
    expect(url).toContain("q=WN247");
    expect(url).toContain("page=2");
    expect(url).toContain("section=explore");
    expect(url).toContain("selected=abc");
    expect(url).toContain("edition=edition");
  });
});

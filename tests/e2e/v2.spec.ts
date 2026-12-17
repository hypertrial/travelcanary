import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test("verified edition supports exploration and permanent evidence", async ({
  page,
  request,
}) => {
  const response = await request.get("/api/aviation/v2/latest");
  test.skip(!response.ok(), "No v2 publication is available");
  const study = await response.json();
  await page.goto(`/?edition=${study.edition}`);
  await expect(
    page.getByRole("heading", {
      name: study.feature ? "Where Did the Delay Go?" : "Follow the Evidence.",
    }),
  ).toBeVisible();
  await page.getByText("Search Flagged Flights").click();
  await expect(
    page.getByText(
      `${study.flights.length.toLocaleString("en-US")} matching records`,
    ),
  ).toBeVisible();
  if (study.flights.length) {
    const flight = study.flights[0];
    await page.getByLabel("Date, Airline, Flight, or Route").fill(flight.date);
    await expect(page).toHaveURL(/q=/);
    await expect(
      page.getByRole("link", { name: "View Record" }).first(),
    ).toBeVisible();
    await page.getByRole("link", { name: "View Record" }).first().click();
    await expect(
      page.getByRole("heading", { name: `${flight.carrier} ${flight.flight}` }),
    ).toBeVisible();
  }
  await page.goto(`/?edition=${study.edition}`);
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBeTruthy();
});

test("the suggested flight search works and the crossover distinguishes the rates", async ({
  page,
  request,
}) => {
  const res = await request.get("/api/aviation/v2/latest");
  test.skip(!res.ok(), "v2 is absent");
  const study = await res.json();
  test.skip(
    !study.feature,
    "This edition has no supported flight investigation",
  );
  for (const width of [320, 390, 768]) {
    await page.setViewportSize({ width, height: 844 });
    for (const url of ["/", "/findings/southwest-delay-attribution"]) {
      await page.goto(url);
      await page.evaluate(() => document.fonts.ready);
      await expect(
        page.getByRole("heading", { name: "Where Did the Delay Go?" }),
      ).toBeVisible();
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth),
        url,
      ).toBeLessThanOrEqual(width);
    }
  }
  await page.goto("/");
  await page.getByText("Search Flagged Flights").click();
  if (study.flights.some((f: { flight: string }) => f.flight === "")) {
    await page
      .getByRole("combobox", { name: "Rule", exact: true })
      .selectOption("flight_number_missing");
    await page.getByRole("link", { name: "View Record" }).first().click();
    await expect(page).toHaveURL(/\/unreported\/[a-f0-9]{64}\?edition=/);
    await expect(
      page.getByRole("heading", { name: /Flight number missing/ }),
    ).toBeVisible();
    await expect(
      page.getByText(/The source leaves the flight number blank/),
    ).toBeVisible();
    await page.goto("/");
    await page.getByText("Search Flagged Flights").click();
  }
  await page.getByLabel("Date, Airline, Flight, or Route").fill("WN 247");
  await expect(
    page.getByRole("cell", { name: "WN 247", exact: true }).first(),
  ).toBeVisible();
  const expected = study.flights.filter(
    (row: { carrier: string; flight: string }) =>
      row.carrier === "WN" && row.flight === "247",
  ).length;
  for (const value of ["WN 247", "wn247"]) {
    await page.getByRole("searchbox").fill(value);
    await expect(
      page.getByText(expected.toLocaleString("en-US") + " matching records", {
        exact: true,
      }),
    ).toBeVisible();
  }
  if (study.feature.scenario) {
    await page.getByText("Explore Cancellation Sensitivity").click();
    await page
      .getByRole("slider")
      .fill(String(study.feature.scenario.threshold));
    await expect(page.getByText(/Southwest would rank/)).toContainText(
      "United would rank #2",
    );
  }
});

test("explorer recovers from a failed request and restores a shared filter", async ({
  page,
  request,
}) => {
  const res = await request.get("/api/aviation/v2/latest");
  test.skip(!res.ok(), "No v2 publication is available");
  await page.route(
    "**/api/aviation/v2/latest?*",
    (route) => route.fulfill({ status: 503, body: "Unavailable" }),
    { times: 1 },
  );
  await page.goto("/");
  await page.getByText("Search Flagged Flights").click();
  await expect(
    page.getByRole("alert").filter({ hasText: "Explorer data" }),
  ).toBeVisible();
  await expect(page.getByText("0 matching records")).toHaveCount(0);
  await page.getByRole("button", { name: "Try Again" }).click();
  await expect(page.locator("#explore summary").first()).toBeFocused();
  const query = page.getByRole("searchbox");
  await expect(query).toBeVisible();
  const depth = await page.evaluate(() => history.length);
  await query.pressSequentially("zzzzz");
  await expect(page.getByText("0 matching records")).toBeVisible();
  expect(await page.evaluate(() => history.length)).toEqual(depth);
  await page.reload();
  await expect(query).toHaveValue("zzzzz");
  await page.getByRole("button", { name: "Clear Filters" }).click();
  await expect(query).toHaveValue("");
  await expect(query).toBeFocused();
  await page.getByText("Compare Airline Months").click();
  await expect(
    page.getByRole("region", { name: "Monthly Count Gaps" }),
  ).toHaveAttribute("tabindex", "0");
  expect(
    (await new AxeBuilder({ page }).include("#explore").analyze()).violations,
  ).toEqual([]);
});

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
  await expect(page).toHaveTitle("TravelCanary by Hypertrial Labs");
  await expect(
    page.getByRole("heading", {
      name: study.feature ? "Where Did the Delay Go?" : "Follow the Evidence",
    }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Explore Flights" }).click();
  await expect(
    page.getByText(
      `${study.flights.length.toLocaleString("en-US")} matching records`,
    ),
  ).toBeVisible();
  if (study.flights.length) {
    const flight = study.flights[0];
    await page.getByLabel("Date, Airline, Flight, or Route").fill(flight.date);
    const record = page.getByRole("link", { name: "View Record" }).first();
    await expect(record).toHaveAttribute(
      "href",
      new RegExp(`[?&]q=${flight.date}(&|$)`),
    );
    await record.click();
    await page.waitForURL(
      (url) =>
        url.pathname.endsWith(`/${flight.recordId}`) &&
        url.searchParams.get("edition") === study.edition &&
        url.searchParams.get("q") === flight.date,
    );
    await expect(
      page.getByRole("heading", {
        name: `${flight.carrier} ${flight.flight || "· Flight number missing"}`,
        exact: true,
      }),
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
  await page.getByRole("button", { name: "Explore Flights" }).click();
  if (study.flights.some((f: { flight: string }) => f.flight === "")) {
    await page
      .getByRole("combobox", { name: "Rule", exact: true })
      .selectOption("flight_number_missing");
    await page.getByRole("link", { name: "View Record" }).first().click();
    await expect(page).toHaveURL(/\/unreported\/[a-f0-9]{64}\?edition=/);
    await expect(
      page.getByRole("heading", { name: /Flight number missing/, level: 1 }),
    ).toBeVisible();
    await expect(page.getByText(/The flight number is blank/)).toBeVisible();
    await page.goto("/");
    await page.getByRole("button", { name: "Explore Flights" }).click();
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
    await page.getByRole("button", { name: "Check the Evidence" }).click();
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
  await page.getByRole("button", { name: "Explore Flights" }).click();
  await expect(
    page.getByRole("alert").filter({ hasText: "Explorer data" }),
  ).toBeVisible();
  await expect(page.getByText("0 matching records")).toHaveCount(0);
  await page.getByRole("button", { name: "Try Again" }).click();
  await expect(page.locator("#explore")).toBeFocused();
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
  await page.getByText("Monthly Rates and Coverage Table").click();
  await expect(
    page.getByRole("region", { name: "Monthly Count Gaps" }),
  ).toHaveAttribute("tabindex", "0");
  expect(
    (await new AxeBuilder({ page }).include("#explore-panel").analyze())
      .violations,
  ).toEqual([]);
});

test("explorer preserves the selected record and offers exports", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Explore Flights" }).click();
  const search = page.getByRole("searchbox");
  await search.fill("WN 247");
  await page
    .getByRole("button", { name: "Select", exact: true })
    .first()
    .click();
  await expect(
    page.getByRole("region", { name: "Selected Flight" }),
  ).toBeVisible();
  await expect(page).toHaveURL(/selected=/);
  await page.reload();
  await expect(search).toHaveValue("WN 247");
  await expect(
    page.getByRole("region", { name: "Selected Flight" }),
  ).toBeVisible();
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download Filtered CSV" }).click();
  expect((await download).suggestedFilename()).toMatch(/\.csv$/);
  await page.getByRole("link", { name: "View Record" }).first().click();
  await expect(page).toHaveURL(/edition=/);
  await expect(
    page.getByRole("link", { name: "Download Flight JSON" }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Back to Explore" }).click();
  await expect(search).toHaveValue("WN 247");
  await expect(
    page.getByRole("region", { name: "Selected Flight" }),
  ).toBeVisible();
});

test("monthly chart and chronology are keyboard operable", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Explore Flights" }).click();
  const chart = page.getByRole("group", {
    name: "Monthly zero-cause rate chart",
  });
  const month = chart.getByRole("button").first();
  await month.focus();
  await page.keyboard.press("Enter");
  await expect(month).toHaveAttribute("aria-pressed", "true");
  await page.keyboard.press("ArrowRight");
  await expect(chart.getByRole("button").nth(1)).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  await page.getByRole("button", { name: "Clear Filters" }).click();
  await page
    .getByRole("button", { name: "Select", exact: true })
    .first()
    .click();
  const selected = page.getByRole("region", { name: "Selected Flight" });
  const event = selected.getByRole("button", { name: /Recorded Departure/ });
  await event.focus();
  await page.keyboard.press("Enter");
  await expect(event).toHaveAttribute("aria-pressed", "true");
});

test("homepage fits the seven target viewports", async ({ page }) => {
  for (const [width, height] of [
    [320, 568],
    [390, 844],
    [430, 932],
    [768, 1024],
    [1280, 800],
    [1440, 900],
    [1920, 1080],
  ]) {
    await page.setViewportSize({ width, height });
    await page.goto("/");
    await expect(
      page.getByRole("heading", { name: "Where Did the Delay Go?" }),
    ).toBeVisible();
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
      `${width}×${height}`,
    ).toBeLessThanOrEqual(width);
  }
});

test("a desktop month selection stays visible on a narrow screen", async ({
  page,
  request,
}) => {
  const study = await (await request.get("/api/aviation/v2/latest")).json();
  const month = study.coverage[0].month;
  const through = study.coverage.at(-1).month;
  await page.setViewportSize({ width: 320, height: 568 });
  await page.goto(
    `/?edition=${study.edition}&carrier=WN&month=${month}&through=${through}&section=explore`,
  );
  await expect(
    page
      .getByRole("group", { name: "Monthly zero-cause rate chart" })
      .getByRole("button", { name: new RegExp("^" + month) }),
  ).toHaveAttribute("aria-pressed", "true");
  await expect(
    page.getByRole("combobox", { name: "Airline", exact: true }),
  ).toHaveValue(/SOUTHWEST/);
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(320);
});

test("unavailable cited editions cannot silently switch to current data", async ({
  page,
}) => {
  await page.goto("/?edition=" + "0".repeat(64));
  await expect(
    page.getByRole("heading", { name: "Publication Unavailable" }),
  ).toBeVisible();
  await expect(
    page.getByRole("link", { name: "View the Current Edition" }),
  ).toBeVisible();
  await expect(page.locator('meta[name="robots"]')).toHaveAttribute(
    "content",
    /noindex/,
  );
});

test("narrow monthly evidence and cited navigation remain usable", async ({
  page,
  request,
}) => {
  const { edition } = await (
    await request.get("/api/aviation/v2/latest")
  ).json();
  const pin = "?edition=" + edition;
  await page.setViewportSize({ width: 320, height: 680 });
  await page.goto("/coverage" + pin);
  await expect(page.locator(".wordmark")).toHaveAttribute("href", "/" + pin);
  await page.getByRole("link", { name: "Privacy" }).click();
  await expect(page).toHaveURL("/privacy" + pin);
  await page.locator(".wordmark").click();
  await expect(page).toHaveURL("/" + pin);
  await page.getByRole("button", { name: "Explore Flights" }).click();
  const summary = page.getByText("Monthly Rates and Coverage Table", {
    exact: true,
  });
  await summary.press("Enter");
  const table = page.getByRole("table", { name: "Monthly Rates and Coverage" });
  await expect(table).toBeVisible();
  expect(
    await table.evaluate(
      (el) => el.scrollWidth <= el.parentElement!.clientWidth,
    ),
  ).toBe(true);
  await expect(
    table.locator("tbody tr").first().locator("td[data-label]"),
  ).toHaveCount(10);
  const first = table.getByRole("button").first();
  expect(
    await first.evaluate(
      (el) =>
        el.getBoundingClientRect().top -
        el.closest("table")!.getBoundingClientRect().top,
    ),
  ).toBeLessThan(120);
  await first.press("Enter");
  await expect(first).toHaveAttribute("aria-pressed", "true");
  await table.getByRole("button", { name: "View results" }).press("Enter");
  await expect(page.locator("#flight-results")).toBeFocused();
  await page.goto("/airlines/WN/2026-06" + pin + "&q=WN247&through=2026-10");
  await page.getByRole("link", { name: "Back to Explore" }).click();
  await expect(page.getByRole("searchbox")).toHaveValue("WN247");
  await expect(page).toHaveURL(/through=2026-10/);
  await expect(page.getByLabel("Airline", { exact: true })).toHaveValue(
    /SOUTHWEST/,
  );
  await expect(page.getByLabel("Month", { exact: true })).toHaveValue(
    "2026-06",
  );
  await page.goto("/missing-reader-page");
  await page.getByRole("link", { name: "View the Current Edition" }).click();
  await expect(page).toHaveURL("/");
});

test("monthly evidence preserves All Airlines and the displayed edition", async ({
  page,
  request,
}) => {
  const study = await (await request.get("/api/aviation/v2/latest")).json();
  const month = "2026-06";
  await page.goto("/?month=" + month);
  const airline = page.getByLabel("Airline", { exact: true });
  await expect(airline).toHaveValue("");
  const results = page.locator("#flight-results");
  const count = await results.innerText();
  await page.getByRole("link", { name: "Open Monthly Evidence" }).click();
  await expect(page).toHaveURL(new RegExp("edition=" + study.edition));
  await page.getByRole("link", { name: "Back to Explore" }).click();
  await expect(airline).toHaveValue("");
  await expect(page.getByLabel("Month", { exact: true })).toHaveValue(month);
  await expect(results).toHaveText(count);
  await expect(page).toHaveURL(new RegExp("edition=" + study.edition));
});

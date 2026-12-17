import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { publication } from "../fixtures/publication";

test("unavailable publication provides a useful empty state", async ({
  page,
}) => {
  await page.route("**/api/aviation/v1/latest", (route) =>
    route.fulfill({ status: 503 }),
  );
  await page.goto("/legacy");
  await expect(
    page.getByRole("heading", { name: "Start with the source." }),
  ).toBeVisible();
  await expect(
    page.getByText("travelcanary backfill --months 36"),
  ).toBeVisible();
});

test.describe("published investigation", () => {
  test.beforeEach(async ({ page }) => {
    await page.route("**/api/aviation/v1/latest", (route) =>
      route.fulfill({ json: publication }),
    );
  });
  test("older observations remain selectable in an extended study", async ({
    page,
  }) => {
    const extended = structuredClone(publication);
    extended.coverage.unshift({
      month: "2023-01",
      report: "baseline",
      flights: "missing",
      note: "",
    });
    extended.rows.unshift({ ...publication.rows[0], month: "2023-01" });
    for (let i = 1; i < 36; i++) {
      extended.coverage.push({
        month: new Date(Date.UTC(2023, i, 1)).toISOString().slice(0, 7),
        report: "missing",
        flights: "missing",
        note: "",
      });
    }
    await page.route("**/api/aviation/v1/latest", (route) =>
      route.fulfill({ json: extended }),
    );
    await page.goto("/legacy?carrier=ALPHA%20AIRLINES&month=2023-01");
    await expect(
      page.getByRole("button", { name: /Jan 2023, difference/ }),
    ).toHaveAttribute("aria-pressed", "true");
  });
  test("selects the leading finding, exposes evidence and coverage", async ({
    page,
  }) => {
    await page.goto("/legacy");
    await expect(
      page.getByRole("heading", { name: /Bravo Airlines has 2 months/ }),
    ).toBeVisible();
    await expect(
      page.getByRole("heading", { name: /Bravo Airlines.*Feb 2026/ }),
    ).toBeVisible();
    await expect(
      page.getByRole("link", { name: "Download evidence" }),
    ).toHaveAttribute("href", publication.rows[2].evidence);
    await expect(
      page.getByRole("link", { name: /Download replay kit/ }),
    ).toHaveAttribute("href", publication.kit);
    await page.getByText("View month-by-month coverage").click();
    await expect(
      page.getByText(/Report missing · flights missing · Download unavailable/),
    ).toBeVisible();
    await expect(
      page.getByText(/Supplied research baseline · Page 2/),
    ).toBeVisible();
  });
  test("URL selections and keyboard-accessible chart retain the selected observation", async ({
    page,
  }) => {
    await page.goto("/legacy?carrier=BRAVO%20AIRLINES&month=2026-01");
    const january = page.getByRole("button", {
      name: /Jan 2026, difference 8/,
    });
    await expect(january).toHaveAttribute("aria-pressed", "true");
    const february = page.getByRole("button", {
      name: /Feb 2026, difference 10/,
    });
    await february.focus();
    await page.keyboard.press("Enter");
    await expect(february).toHaveAttribute("aria-pressed", "true");
    await expect(page).toHaveURL(/month=2026-02/);
    await page
      .getByLabel("Airline", { exact: true })
      .selectOption("ALPHA AIRLINES");
    await expect(
      page.getByRole("heading", { name: /Alpha Airlines.*Jan 2026/ }),
    ).toBeVisible();
    await expect(page).toHaveURL(/carrier=ALPHA\+AIRLINES/);
    await page.goBack();
    await expect(
      page.getByRole("button", { name: /Feb 2026, difference 10/ }),
    ).toHaveAttribute("aria-pressed", "true");
  });
  test("supports accessibility and avoids page-level horizontal overflow", async ({
    page,
  }) => {
    await page.goto("/legacy");
    await expect(page.getByText("Current investigation")).toBeVisible();
    const violations = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
      .analyze();
    expect(violations.violations).toEqual([]);
    const dimensions = await page.evaluate(() => ({
      width: document.documentElement.scrollWidth,
      viewport: document.documentElement.clientWidth,
    }));
    expect(dimensions.width).toBeLessThanOrEqual(dimensions.viewport);
  });
  test("does not call inconclusive results compatible", async ({ page }) => {
    const inconclusive = structuredClone(publication);
    inconclusive.rows.forEach((r) => {
      r.checks = { counts: "UNKNOWN", wide: "UNKNOWN", percentages: "UNKNOWN" };
    });
    await page.route("**/api/aviation/v1/latest", (route) =>
      route.fulfill({ json: inconclusive }),
    );
    await page.goto("/legacy");
    await expect(
      page.getByText(
        "The available reports are compatible with the rounding model.",
      ),
    ).toHaveCount(0);
  });
});

import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { createHash } from "node:crypto";

const digest = (bytes: Buffer) =>
  createHash("sha256").update(bytes).digest("hex");

test("official edition and linked evidence are available and bound to the candidate", async ({
  page,
  request,
}) => {
  const revision = process.env.TRAVELCANARY_RELEASE_SHA;
  expect(revision).toMatch(/^[a-f0-9]{40}$/);
  const health = await request.get("/api/aviation/v2/health");
  expect(health.ok()).toBeTruthy();
  const status = await health.json();
  expect(status.mode).toBe("official");
  // A frozen local study has no scheduled freshness checks.
  expect(status.gap).toBeFalsy();
  if (!status.lastSuccess) expect(status.status).toBe("snapshot");
  expect(status.revision).toBe(revision);
  expect(status.reports).toBeGreaterThanOrEqual(36);
  expect(status.matched).toBeGreaterThanOrEqual(12);
  expect(status.edition).toMatch(/^[a-f0-9]{64}$/);
  expect(status.edition).toBe(process.env.TRAVELCANARY_RELEASE_EDITION);
  const manifest = await request.get(
    "/api/aviation/v2/assets/" + status.edition + ".json",
  );
  expect(manifest.ok()).toBeTruthy();
  expect(digest(await manifest.body())).toBe(status.edition);
  const response = await request.get(
    `/api/aviation/v2/latest?edition=${status.edition}`,
  );
  expect(response.ok()).toBeTruthy();
  const study = await response.json();
  expect(study.edition).toBe(status.edition);
  expect(study).toEqual({
    ...(await manifest.json()),
    edition: status.edition,
  });
  expect(study.mode).toBe("official");
  expect(study.revision).toBe(revision);
  expect(study.feature.flight).toMatchObject({
    date: "2026-06-01",
    carrier: "WN",
    flight: "247",
    origin: "LAS",
    destination: "SNA",
  });
  const kit = await request.get(study.kit);
  expect(kit.ok()).toBeTruthy();
  expect(digest(await kit.body())).toBe(
    study.kit.split("/").pop().slice(0, 64),
  );
  const row = study.rows.find(
    (r: { month: string; code: string }) =>
      r.month === "2026-06" && r.code === "WN",
  );
  expect(row).toBeTruthy();
  const evidence = await request.get(row.evidence);
  expect(evidence.ok()).toBeTruthy();
  expect(digest(await evidence.body())).toBe(
    row.evidence.split("/").pop().slice(0, 64),
  );
  await page.goto("/");
  await expect(
    page.getByRole("link", { name: "Read the Finding" }),
  ).toHaveAttribute(
    "href",
    "/findings/southwest-delay-attribution?edition=" + status.edition,
  );
  await expect(page.locator(".comparison dd").first()).toContainText("127");
  await expect(page.locator(".comparison dd").last()).toContainText(/^0\s*min/);
  await page.goto(`/?edition=${status.edition}`);
  await expect(
    page.getByRole("heading", { name: "Where Did the Delay Go?" }),
  ).toBeVisible();
  await expect(page.locator(".comparison dd").first()).toContainText("127");
  await page.getByRole("button", { name: "Check the Evidence" }).click();
  await expect(
    page.getByRole("region", { name: "Featured Flight Evidence" }),
  ).toBeVisible();
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  await page.getByRole("button", { name: "Explore Flights" }).click();
  await expect(page.getByRole("searchbox")).toBeVisible();
  await page.getByRole("searchbox").fill("WN247");
  await expect(
    page.getByRole("link", { name: "View Record" }).first(),
  ).toBeVisible();
  await expect(
    page.getByRole("region", { name: "Explore Flights" }),
  ).toBeVisible();
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
});

test("supported viewport widths preserve the primary comparison", async ({
  page,
  request,
}) => {
  const health = await (await request.get("/api/aviation/v2/health")).json();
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
    await page.goto(`/?edition=${health.edition}`);
    await expect(
      page.getByRole("heading", { name: "Where Did the Delay Go?" }),
    ).toBeVisible();
    await expect(
      page.getByText("Arrival Delay", { exact: true }).first(),
    ).toBeVisible();
    await expect(
      page.getByText("Assigned Delay", { exact: true }).first(),
    ).toBeVisible();
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
  }
});

import { test, expect } from "@playwright/test";
import { PublicationSchema } from "../../src/lib/contract";

test("local publication, health and evidence agree", async ({
  page,
  request,
}) => {
  const latest = await request.get("/api/aviation/v1/latest");
  test.skip(
    latest.status() === 503,
    "No local aviation publication is available",
  );
  expect(latest.ok()).toBeTruthy();
  const publication = PublicationSchema.parse(await latest.json());
  const health = await request.get("/api/aviation/v1/health");
  expect(health.ok()).toBeTruthy();
  const status = await health.json();
  expect(status.observations).toBe(publication.rows.length);
  expect(status.months).toBe(publication.coverage.length);
  expect(status.revision).toBe(publication.revision);
  const kit = await request.get(publication.kit);
  expect(kit.ok()).toBeTruthy();
  expect((await kit.body()).subarray(0, 2).toString()).toBe("PK");
  test.skip(publication.rows.length === 0, "Publication has no observations");
  const row = publication.rows[0];
  const evidence = await request.get(row.evidence);
  expect(evidence.ok()).toBeTruthy();
  expect(await evidence.json()).toBeTruthy();
  expect(
    row.scheduled -
      row.on_time -
      row.cancelled -
      row.diverted -
      row.causes.reduce((a, b) => a + b, 0),
  ).toBe(row.gap);
  await page.goto(
    `/legacy?carrier=${encodeURIComponent(row.carrier)}&month=${row.month}`,
  );
  await expect(
    page.getByRole("link", { name: "Download evidence" }),
  ).toHaveAttribute("href", row.evidence);
  await expect(
    page.getByText(
      row.source === "baseline"
        ? /Supplied research baseline · Page/
        : /Source report · Page/,
    ),
  ).toBeVisible();
});

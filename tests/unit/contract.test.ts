import { describe, expect, it } from "vitest";
import { PublicationSchema } from "../../src/lib/contract";
import { publication } from "../fixtures/publication";

describe("aviation publication contract", () => {
  it("accepts an internally consistent publication", () =>
    expect(PublicationSchema.safeParse(publication).success).toBe(true));
  it("rejects a mismatched mathematical reconstruction", () => {
    const changed = structuredClone(publication);
    changed.rows[0].gap = 5;
    expect(PublicationSchema.safeParse(changed).success).toBe(false);
  });
  it("rejects duplicate carrier months and duplicate coverage", () => {
    const changed = structuredClone(publication);
    changed.rows.push(changed.rows[0]);
    expect(PublicationSchema.safeParse(changed).success).toBe(false);
    const other = structuredClone(publication);
    other.coverage.push(other.coverage[0]);
    expect(PublicationSchema.safeParse(other).success).toBe(false);
  });
  it("rejects source coverage mismatch and foreign asset paths", () => {
    const changed = structuredClone(publication);
    changed.coverage[0].report = "missing";
    expect(PublicationSchema.safeParse(changed).success).toBe(false);
    const other = structuredClone(publication);
    other.rows[0].evidence = "/api/aviation/v1/assets/../../secret.json";
    expect(PublicationSchema.safeParse(other).success).toBe(false);
  });
});

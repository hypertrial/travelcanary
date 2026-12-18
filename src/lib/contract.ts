import { z } from "zod";

const month = z.string().regex(/^20\d\d-(0[1-9]|1[0-2])$/);
const hash = z.string().regex(/^[a-f0-9]{64}$/);
const number = z.number().int().nonnegative().safe();
const verdict = z.enum([
  "SAT",
  "UNSAT",
  "UNKNOWN",
  "UNAVAILABLE",
  "TIMEOUT",
  "ERROR",
]);
const evidence = z
  .string()
  .regex(/^\/api\/aviation\/v1\/assets\/[a-f0-9]{64}\.json$/);
export const row = z
  .object({
    month,
    carrier: z.string().min(2).max(90),
    scheduled: number,
    on_time: number,
    cancelled: number,
    diverted: number,
    causes: z.array(number).length(5),
    causePcts: z.array(z.string().regex(/^\d{1,3}\.\d\d$/)).length(5),
    impliedLate: number,
    causeSum: number,
    gap: z.number().int(),
    checks: z.object({ counts: verdict, wide: verdict, percentages: verdict }),
    source: z.enum(["baseline", "report"]),
    url: z
      .string()
      .regex(/^https:\/\/www\.transportation\.gov\/[^\s]+$/)
      .or(z.literal("")),
    page: number,
    sha256: hash,
    evidence,
    flightStatus: verdict,
    reliability: verdict,
    revisions: number,
  })
  .strict()
  .refine(
    (r) =>
      r.impliedLate === r.scheduled - r.on_time - r.cancelled - r.diverted &&
      r.causeSum === r.causes.reduce((x, y) => x + y, 0) &&
      r.gap === r.impliedLate - r.causeSum,
  );
export const coverage = z
  .object({
    month,
    report: z.enum(["available", "baseline", "missing", "invalid"]),
    flights: z.enum(["available", "missing", "invalid"]),
    note: z.string().max(512),
  })
  .strict();

export const PublicationSchema = z
  .object({
    version: z.literal("aviation/v1"),
    generatedAt: z.iso.datetime(),
    revision: z.string().max(80),
    rows: z.array(row).max(8192),
    coverage: z.array(coverage).max(600),
    kit: z.string().regex(/^\/api\/aviation\/v1\/assets\/[a-f0-9]{64}\.zip$/),
  })
  .strict()
  .refine(
    (p) =>
      new Set(p.rows.map((r) => r.month + r.carrier)).size === p.rows.length &&
      new Set(p.coverage.map((c) => c.month)).size === p.coverage.length &&
      p.rows.every((r) =>
        p.coverage.some(
          (c) =>
            c.month === r.month &&
            (r.source === "report"
              ? c.report === "available"
              : c.report === "baseline"),
        ),
      ),
  );
export type Publication = z.infer<typeof PublicationSchema>;
export type Row = z.infer<typeof row>;
export type Coverage = z.infer<typeof coverage>;
export type Verdict = z.infer<typeof verdict>;

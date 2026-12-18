import { createHmac } from "node:crypto";
import { beforeEach, afterEach, describe, expect, it, vi } from "vitest";
const put = vi.hoisted(() => vi.fn());
vi.mock("@vercel/blob", () => ({ put }));
import { POST } from "@/app/api/spend/route";
describe("spend webhook", () => {
  beforeEach(() => {
    vi.stubEnv("SPEND_WEBHOOK_SECRET", "secret");
    vi.stubEnv("CONTROL_BLOB_READ_WRITE_TOKEN", "control");
    vi.stubEnv("SPEND_BUDGET_ID", "budget");
    vi.stubEnv("SPEND_TEAM_ID", "team");
    put.mockReset();
  });
  afterEach(() => vi.unstubAllEnvs());
  it("pauses only for authenticated events from the configured budget", async () => {
    const body = JSON.stringify({
      type: "budget.reached",
      payload: { budgetId: "budget", teamId: "team", thresholdPercent: 75 },
    });
    const signature = createHmac("sha1", "secret").update(body).digest("hex");
    expect(
      (
        await POST(
          new Request("https://example.test", {
            method: "POST",
            body,
            headers: { "x-vercel-signature": signature },
          }),
        )
      ).status,
    ).toBe(204);
    expect(put).toHaveBeenCalledOnce();
    expect(
      (
        await POST(
          new Request("https://example.test", {
            method: "POST",
            body,
            headers: { "x-vercel-signature": "0".repeat(40) },
          }),
        )
      ).status,
    ).toBe(401);
    expect(put).toHaveBeenCalledOnce();
  });
  it("never clears a pause when an earlier warning arrives late", async () => {
    for (const thresholdPercent of [90, 100, 50]) {
      const body = JSON.stringify({
        type: "budget.reached",
        payload: { budgetId: "budget", teamId: "team", thresholdPercent },
      });
      await POST(
        new Request("https://example.test", {
          method: "POST",
          body,
          headers: {
            "x-vercel-signature": createHmac("sha1", "secret")
              .update(body)
              .digest("hex"),
          },
        }),
      );
    }
    expect(put).toHaveBeenCalledTimes(2);
    for (const [key, body] of put.mock.calls) {
      expect(key).toBe("worker/spend.json");
      expect(JSON.parse(body)).toEqual({ paused: true });
    }
  });
  it("rejects an oversized stream even when content-length is absent", async () => {
    const stream = new ReadableStream({
      start(c) {
        c.enqueue(new Uint8Array(16385));
        c.close();
      },
    });
    const request = new Request("https://example.test", {
      method: "POST",
      body: stream,
      duplex: "half",
    } as RequestInit);
    expect((await POST(request)).status).toBe(413);
    expect(put).not.toHaveBeenCalled();
  });
});

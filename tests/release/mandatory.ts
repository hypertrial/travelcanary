import type { Reporter, Suite, FullResult } from "@playwright/test/reporter";
export default class Mandatory implements Reporter {
  private suite?: Suite;
  onBegin(_: unknown, suite: Suite) {
    this.suite = suite;
  }
  onEnd(result: FullResult) {
    const tests = this.suite?.allTests() ?? [];
    if (
      result.status !== "passed" ||
      tests.length === 0 ||
      tests.some(
        (t) =>
          t.expectedStatus !== "passed" ||
          t.results.length !== 1 ||
          t.results[0].status !== "passed",
      )
    ) {
      console.error("Every release test must run once and pass.");
      return Promise.resolve({ status: "failed" as const });
    }
    return Promise.resolve({ status: "passed" as const });
  }
}

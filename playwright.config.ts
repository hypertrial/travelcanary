import { defineConfig } from "@playwright/test";
const port = Number(process.env.PLAYWRIGHT_PORT ?? 3141);
if (!Number.isInteger(port) || port < 1024 || port > 65535) {
  throw new Error("Invalid PLAYWRIGHT_PORT");
}
const baseURL = `http://127.0.0.1:${port}`;

export default defineConfig({
  testDir: "tests/e2e",
  use: { baseURL, trace: "retain-on-failure" },
  projects: [
    ...(process.platform === "linux" || process.env.TRAVELCANARY_FIREFOX === "1"
      ? [
          {
            name: "firefox",
            use: {
              browserName: "firefox" as const,
              viewport: { width: 1280, height: 800 },
            },
          },
        ]
      : []),
    {
      name: "chromium",
      use: { browserName: "chromium", viewport: { width: 1400, height: 960 } },
    },
    {
      name: "webkit",
      use: { browserName: "webkit", viewport: { width: 390, height: 844 } },
    },
  ],
  webServer: {
    command: `npm run start -- -H 127.0.0.1 -p ${port}`,
    url: `${baseURL}/api/healthz`,
    reuseExistingServer: false,
  },
});

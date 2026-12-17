import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "tests/e2e",
  use: { baseURL: "http://127.0.0.1:3141", trace: "retain-on-failure" },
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
    command: "npm run start -- -p 3141",
    url: "http://127.0.0.1:3141/api/healthz",
    reuseExistingServer: false,
  },
});

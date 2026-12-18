import { defineConfig, devices } from "@playwright/test";

const baseURL = process.env.TRAVELCANARY_RELEASE_URL;
if (!baseURL) throw new Error("TRAVELCANARY_RELEASE_URL is required");
const origin = new URL(baseURL);
if (
  origin.protocol !== "https:" ||
  origin.origin !== baseURL.replace(/\/$/, "")
)
  throw Error("Use the protected HTTPS deployment origin");
export default defineConfig({
  testDir: "tests/release",
  forbidOnly: true,
  retries: 0,
  reporter: [["list"], ["./tests/release/mandatory.ts"]],
  use: {
    baseURL,
    storageState: process.env.TRAVELCANARY_RELEASE_STORAGE,
    trace: "off",
  },
  projects: [
    {
      name: "chromium",
      use: { browserName: "chromium", viewport: { width: 1440, height: 900 } },
    },
    {
      name: "firefox",
      use: { browserName: "firefox", viewport: { width: 1280, height: 800 } },
    },
    {
      name: "webkit-mobile",
      use: { ...devices["iPhone 13"], browserName: "webkit" },
    },
    {
      name: "tablet",
      use: {
        browserName: "chromium",
        viewport: { width: 768, height: 1024 },
        hasTouch: true,
      },
    },
  ],
});

import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./tests",
  workers: 1,
  timeout: 45000,
  use: {
    baseURL: process.env.RELAY_URL || "http://127.0.0.1:8322",
    channel: process.env.BROWSER_CHANNEL || "chrome",
    viewport: { width: 1440, height: 920 },
  },
});

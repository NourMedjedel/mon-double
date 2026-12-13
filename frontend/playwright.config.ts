import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./e2e",
  testMatch: "**/*.pw.ts",
  workers: 1,
  use: {
    baseURL: "http://127.0.0.1:4174/mon-double/",
    channel: process.env.CHROME_CHANNEL || undefined,
    reducedMotion: "reduce",
  },
  projects: [
    { name: "mobile", use: { viewport: { width: 390, height: 844 } } },
    { name: "desktop", use: { viewport: { width: 1280, height: 900 } } },
  ],
  webServer: {
    command:
      "npm run build:pages && npm exec vite -- preview --mode pages --host 127.0.0.1 --port 4174 --strictPort",
    url: "http://127.0.0.1:4174/mon-double/",
    reuseExistingServer: !process.env.CI,
  },
});

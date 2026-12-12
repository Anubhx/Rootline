import { defineConfig, devices } from "@playwright/test";

const PORT = 3130;
// CI runners ship Chrome, and so does a developer machine, so no browser download is needed.
const channel = "chrome";

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["github"], ["list"]] : "list",
  use: { baseURL: `http://127.0.0.1:${PORT}`, trace: "retain-on-failure" },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], channel, viewport: { width: 1440, height: 900 } } },
    { name: "mobile", use: { ...devices["Pixel 7"], channel } },
  ],
  webServer: {
    // Serve the production build, the same artifact the Docker image runs.
    command: `sh -c "npm run build && cp -R .next/static .next/standalone/.next/static && PORT=${PORT} HOSTNAME=127.0.0.1 node .next/standalone/server.js"`,
    url: `http://127.0.0.1:${PORT}/healthz`,
    reuseExistingServer: !process.env.CI,
    timeout: 180_000,
  },
});

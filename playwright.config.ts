import { defineConfig, devices } from '@playwright/test';

const isWindows = process.platform === 'win32';
const python = isWindows ? '.venv\\Scripts\\python.exe' : 'python';
const port = 8011;

export default defineConfig({
  testDir: './e2e',
  fullyParallel: false,
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [['list'], ['html', { open: 'never' }]] : 'list',
  timeout: 90_000,
  use: {
    baseURL: `http://127.0.0.1:${port}`,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [
    {
      name: 'desktop',
      use: { ...devices['Desktop Chrome'], viewport: { width: 1280, height: 800 } },
    },
    {
      name: 'mobile',
      use: { ...devices['Pixel 5'] },
    },
  ],
  webServer: {
    command: `${python} -m uvicorn app:app --host 127.0.0.1 --port ${port}`,
    url: `http://127.0.0.1:${port}/api/stats`,
    reuseExistingServer: !process.env.CI,
    timeout: 120_000,
    env: {
      JOBSEARCH_DB_PATH: 'data/e2e.db',
      AUTO_SCAN_INTERVAL_SECONDS: '0',
      GEMINI_API_KEY: '',
      DISCOVER_TOKEN: '',
    },
  },
});

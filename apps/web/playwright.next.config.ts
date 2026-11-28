import {defineConfig, devices} from '@playwright/test';

export default defineConfig({
  testDir: '../../tests/e2e/real', testMatch: 'next-stage-ui.spec.ts',
  outputDir: '../../tests/e2e/.results/next-stage',
  reporter: [['list'], ['json', {outputFile: '../../tests/e2e/.results/next-stage-report.json'}]],
  timeout: 100_000, expect: {timeout: 15_000}, workers: 1,
  use: {baseURL: process.env.GLASSFLOW_E2E_URL ?? 'http://127.0.0.1:18184', locale: 'ru-RU', timezoneId: 'Asia/Qyzylorda', screenshot: 'only-on-failure'},
  projects: [{name: 'next-real', use: {...devices['Desktop Chrome'], viewport: {width: 1366, height: 768}}}],
});

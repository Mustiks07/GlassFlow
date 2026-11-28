import { defineConfig } from '@playwright/test';
import real from './playwright.real.config';
export default defineConfig({ ...real, testMatch: 'night-run-discovery.spec.ts', timeout: 150_000,
  outputDir: '../../tests/e2e/.results/run-discovery',
  reporter: [['list'], ['json', { outputFile: '../../tests/e2e/.results/run-discovery-report.json' }]],
});

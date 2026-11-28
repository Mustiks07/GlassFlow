import { defineConfig } from '@playwright/test';
import real from './playwright.real.config';
export default defineConfig({ ...real, testMatch: 'night-product.spec.ts', timeout: 120_000,
  outputDir: '../../tests/e2e/.results/night-product',
  reporter: [['list'], ['json', { outputFile: '../../tests/e2e/.results/night-product-report.json' }]],
});

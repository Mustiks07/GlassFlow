import {defineConfig} from '@playwright/test';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const baseURL = process.env.GLASSFLOW_E2E_URL ?? 'http://127.0.0.1:6901';
const target = new URL(baseURL);
if (target.protocol !== 'http:' || target.hostname !== '127.0.0.1' || !target.port) {
  throw new Error('Working-card native E2E requires an explicitly owned loopback HTTP port.');
}
const outputDir = process.env.GLASSFLOW_CARDS_BROWSER_OUTPUT ?? path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../.qa/cards-browser-prepared-list');

export default defineConfig({
  testDir: '../../tests/e2e/real', testMatch: 'working-cards-native.spec.ts',
  outputDir, reporter: [['list'], ['json', {outputFile: path.join(outputDir, 'report.json')}]],
  timeout: 180_000, expect: {timeout: 15_000}, workers: 1, fullyParallel: false,
  use: {baseURL, headless: true, acceptDownloads: true, viewport: {width: 1366, height: 768},
    locale: 'ru-RU', timezoneId: 'Asia/Qyzylorda', trace: 'retain-on-failure', screenshot: 'only-on-failure'},
});

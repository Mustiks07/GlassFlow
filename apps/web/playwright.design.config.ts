import { defineConfig, devices } from '@playwright/test';
export default defineConfig({testDir:'../../tests/e2e/real',testMatch:'design-rebuild.spec.ts',
 outputDir:'../../tests/e2e/.results/design',reporter:[['list'],['json',{outputFile:'../../tests/e2e/.results/design-report.json'}]],
 timeout:90000,expect:{timeout:15000},workers:1,
 use:{baseURL:process.env.GLASSFLOW_E2E_URL??'http://127.0.0.1:8000',locale:'ru-RU',timezoneId:'Asia/Qyzylorda',screenshot:'only-on-failure'},
 projects:[{name:'design-real',use:{...devices['Desktop Chrome'],viewport:{width:1366,height:768}}}]});

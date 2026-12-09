import { defineConfig } from '@playwright/test'
export default defineConfig({
  testDir: './tests',
  workers: 1,
  use: {
    baseURL: 'http://127.0.0.1:5190',
    launchOptions: process.env.SPECIMENFLOW_CHROMIUM ?
      {executablePath: process.env.SPECIMENFLOW_CHROMIUM, args:['--no-sandbox','--disable-dev-shm-usage']} : {},
  },
})

import { resolve } from 'node:path';
import { mkdir, writeFile } from 'node:fs/promises';

const binary = process.env.MX_E2E_BINARY ?? resolve('.cache/desktop-target/debug', process.platform === 'win32' ? 'Educational Video Studio.exe' : 'Educational Video Studio');

async function captureFailure() {
  const { browser } = await import('@wdio/globals');
  await mkdir('.artifacts/desktop', { recursive: true });
  const id = Date.now();
  const outcomes = await Promise.allSettled([
    browser.saveScreenshot(`.artifacts/desktop/failure-${id}.png`),
    browser.getPageSource().then((html) => writeFile(`.artifacts/desktop/failure-${id}.html`, html)),
  ]);
  await writeFile(`.artifacts/desktop/failure-${id}.json`, JSON.stringify(outcomes.map(({ status, reason }) => ({ status, error: reason ? String(reason) : undefined })), null, 2));
}

export const config = {
  runner: 'local', specs: ['./tests/desktop/*.spec.mjs'], maxInstances: 1,
  hostname: '127.0.0.1', port: 4445,
  capabilities: [{ browserName: 'tauri', 'wdio:tauriServiceOptions': { appBinaryPath: binary, driverProvider: 'embedded' } }],
  services: [['tauri', {
    appBinaryPath: binary, driverProvider: 'embedded', startTimeout: 60_000,
    embeddedPort: 4445,
    captureBackendLogs: false, captureFrontendLogs: false,
  }]],
  framework: 'mocha', reporters: ['spec'], logLevel: process.env.MX_E2E_LOG_LEVEL ?? 'warn',
  outputDir: '.artifacts/desktop', waitforTimeout: 10_000,
  connectionRetryCount: 0, connectionRetryTimeout: 20_000,
  mochaOpts: { timeout: 120_000, retries: 0 },
  afterTest: async function (_test, _context, { passed }) {
    if (!passed) await captureFailure();
  },
  afterHook: async function (_test, _context, { error }) { if (error) await captureFailure(); },
  onComplete: async function (exitCode) {
    await mkdir('.artifacts/desktop', { recursive: true });
    await writeFile('.artifacts/desktop/result.json', JSON.stringify({ exitCode, prerequisites: 'fixture', projectCommands: 'real-native', finishedAt: new Date().toISOString() }, null, 2));
  },
};

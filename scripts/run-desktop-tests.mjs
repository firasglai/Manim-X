import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, openSync, closeSync, readFileSync, writeFileSync, unlinkSync } from 'node:fs';
import { resolve } from 'node:path';

const args = process.argv.slice(2);
const skipBuild = args.includes('--skip-build');
if (!process.env.npm_execpath) throw new Error('Run this command with pnpm test:desktop.');
// A single embedded port and application identity belong to one run at a time.
mkdirSync('.cache', { recursive: true });
const lockPath = resolve('.cache/desktop-e2e.lock');
if (existsSync(lockPath)) {
  const owner = Number(readFileSync(lockPath, 'utf8'));
  let alive = Number.isInteger(owner) && owner > 0;
  if (alive) {
    try { process.kill(owner, 0); } catch (error) { if (error.code === 'ESRCH') alive = false; }
  }
  if (alive) throw new Error(`Desktop tests are already running (PID ${owner}). Wait for that run to finish.`);
  unlinkSync(lockPath);
}
const lock = openSync(lockPath, 'wx');
writeFileSync(lock, String(process.pid));
closeSync(lock);
process.on('exit', () => {
  if (existsSync(lockPath) && readFileSync(lockPath, 'utf8') === String(process.pid)) unlinkSync(lockPath);
});
function pnpm(command) {
  const nativePnpm = /\.exe$/i.test(process.env.npm_execpath);
  const result = spawnSync(nativePnpm ? process.env.npm_execpath : process.execPath, [...(nativePnpm ? [] : [process.env.npm_execpath]), ...command], { stdio: 'inherit', env: process.env });
  if (result.error) throw result.error;
  if (result.status !== 0) process.exit(result.status ?? 1);
}
if (!skipBuild) pnpm(['test:desktop:build']);
const candidates = ['Educational Video Studio', 'educational-video-studio'].map((name) =>
  resolve('.cache/desktop-target/debug', name + (process.platform === 'win32' ? '.exe' : '')));
const binary = candidates.find(existsSync);
if (!binary) throw new Error('Desktop test binary missing. Run pnpm test:desktop:build first.');
process.env.MX_E2E_BINARY = binary;
pnpm(['exec', 'wdio', 'run', 'wdio.desktop.conf.mjs', ...args.filter((arg) => arg !== '--skip-build')]);

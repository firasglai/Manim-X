import { spawnSync } from 'node:child_process';
import { resolve } from 'node:path';

if (!process.env.npm_execpath) throw new Error('Run with pnpm test:desktop:build.');
const nativePnpm = /\.exe$/i.test(process.env.npm_execpath);
const result = spawnSync(nativePnpm ? process.env.npm_execpath : process.execPath, [...(nativePnpm ? [] : [process.env.npm_execpath]),
  '--filter', '@educational-video-studio/desktop', 'tauri', 'build', '--debug', '--no-bundle',
  '--features', 'desktop-e2e', '--config', 'src-tauri/tauri.e2e.conf.json',
], {
  stdio: 'inherit',
  // Never replace the developer's running executable or its normal build output.
  env: { ...process.env, VITE_DESKTOP_E2E: '1', CARGO_TARGET_DIR: resolve('.cache/desktop-target') },
});
if (result.error) throw result.error;
process.exit(result.status ?? 1);

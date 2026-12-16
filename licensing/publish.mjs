#!/usr/bin/env node
// Push a signed token to the Cloudflare Worker's KV store.
//
//   node licensing/publish.mjs <customerId>
//
// Needs wrangler logged in (npx wrangler login) and the KV namespace id filled
// in in licensing/worker/wrangler.toml. The key is the licenseId from the token,
// which is what the app asks for at /l/<licenseId>.

import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const customerId = process.argv[2];
if (!customerId) {
  console.error('usage: node licensing/publish.mjs <customerId>');
  process.exit(1);
}

const tokenPath = resolve(here, 'out', `${customerId}.json`);
let document;
try {
  document = JSON.parse(readFileSync(tokenPath, 'utf8'));
} catch (err) {
  console.error(`Cannot read ${tokenPath}\n${err.message}`);
  console.error(`Sign it first: node licensing/sign-license.mjs ${customerId}`);
  process.exit(1);
}

const licenseId = document?.payload?.licenseId;
if (!licenseId) {
  console.error(`${tokenPath} has no payload.licenseId`);
  process.exit(1);
}

const workerDir = resolve(here, 'worker');
if (readFileSync(resolve(workerDir, 'wrangler.jsonc'), 'utf8').includes('PASTE_KV_NAMESPACE_ID_HERE')) {
  console.error('licensing/worker/wrangler.jsonc still has the placeholder KV id.');
  console.error('Run: npx wrangler kv namespace create LICENSES   and paste the id in.');
  process.exit(1);
}

console.log(`publishing ${licenseId}  (status ${document.payload.status}, valid to ${document.payload.validUntil})`);

// Call the pinned wrangler entry point with this Node directly. Going through
// npx would mean spawning npx.cmd, which Node refuses on Windows without a
// shell, and a shell would reintroduce quoting problems.
const wranglerBin = resolve(workerDir, 'node_modules', 'wrangler', 'bin', 'wrangler.js');
if (!existsSync(wranglerBin)) {
  console.error(`Wrangler is not installed in ${workerDir}.`);
  console.error('Run: cd licensing/worker && npm install');
  process.exit(1);
}

execFileSync(
  process.execPath,
  [wranglerBin, 'kv', 'key', 'put', licenseId, '--path', tokenPath, '--binding', 'LICENSES', '--remote'],
  { cwd: workerDir, stdio: 'inherit' },
);

console.log('');
console.log(`Live at:  https://ecoline-licence.firas-dev.workers.dev/l/${licenseId}`);
console.log(`Check it: node licensing/verify.mjs https://ecoline-licence.firas-dev.workers.dev/l/${licenseId}`);

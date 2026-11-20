#!/usr/bin/env node
// Generate the Ed25519 signing keypair for Ecoline Studio licenses.
//
//   node licensing/keygen.mjs
//
// Writes:
//   licensing/keys/signing.private.pem   -> stays on your machine only (gitignored)
//   licensing/keys/signing.public.pem    -> safe to commit
//   licensing/keys/signing.public.raw.b64 -> the 32 raw bytes, base64 — paste into Rust
//
// Run this once. If you ever regenerate it, every license already issued stops
// verifying and every installed build needs a new release.

import { generateKeyPairSync } from 'node:crypto';
import { writeFileSync, existsSync, mkdirSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const keysDir = resolve(here, 'keys');
const privatePath = resolve(keysDir, 'signing.private.pem');
const publicPath = resolve(keysDir, 'signing.public.pem');
const rawPath = resolve(keysDir, 'signing.public.raw.b64');

const force = process.argv.includes('--force');

if (existsSync(privatePath) && !force) {
  console.error(
    `Refusing to overwrite an existing key: ${privatePath}\n` +
      `Regenerating invalidates every issued license. Pass --force if that is really what you want.`,
  );
  process.exit(1);
}

mkdirSync(keysDir, { recursive: true });

const { privateKey, publicKey } = generateKeyPairSync('ed25519');

writeFileSync(privatePath, privateKey.export({ type: 'pkcs8', format: 'pem' }), { mode: 0o600 });
writeFileSync(publicPath, publicKey.export({ type: 'spki', format: 'pem' }));

// Raw 32-byte public key: strip the 12-byte SPKI DER prefix.
const spki = publicKey.export({ type: 'spki', format: 'der' });
const raw = spki.subarray(spki.length - 32);
writeFileSync(rawPath, `${raw.toString('base64')}\n`);

console.log(`private key : ${privatePath}  (gitignored — back it up somewhere safe)`);
console.log(`public key  : ${publicPath}`);
console.log(`public raw  : ${rawPath}`);
console.log('');
console.log('Paste this into the Rust host as the embedded verification key:');
console.log(`  const LICENSE_PUBLIC_KEY_B64: &str = "${raw.toString('base64')}";`);

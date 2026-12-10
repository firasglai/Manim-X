#!/usr/bin/env node
// Sign (or renew) a license token for one customer.
//
//   node licensing/sign-license.mjs <customerId> [--days 14] [--revoke] [--print]
//
// Reads  licensing/customers/<customerId>.json   (the customer record you edit by hand)
// Writes licensing/out/<customerId>.json          (the signed token you publish)
//
// Token layout — one line, two base64url parts:
//   <base64url(payloadJson)>.<base64url(ed25519Signature)>
// The signature covers the payload bytes exactly as encoded, so the verifier
// decodes part 1, checks part 2 over those same bytes, and only then trusts it.

import { sign as edSign, createPrivateKey } from 'node:crypto';
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));

const args = process.argv.slice(2);
const customerId = args.find((a) => !a.startsWith('-'));
if (!customerId) {
  console.error('usage: node licensing/sign-license.mjs <customerId> [--days 14] [--revoke] [--print]');
  process.exit(1);
}

const dayArgIndex = args.indexOf('--days');
const revoke = args.includes('--revoke');
const printOnly = args.includes('--print');

const customerPath = resolve(here, 'customers', `${customerId}.json`);
const outPath = resolve(here, 'out', `${customerId}.json`);
const keyPath = resolve(here, 'keys', 'signing.private.pem');

let customer;
try {
  customer = JSON.parse(readFileSync(customerPath, 'utf8'));
} catch (err) {
  console.error(`Cannot read customer record ${customerPath}\n${err.message}`);
  console.error('Copy customers/example.json to customers/<customerId>.json and edit it.');
  process.exit(1);
}

let privateKey;
try {
  privateKey = createPrivateKey(readFileSync(keyPath, 'utf8'));
} catch (err) {
  console.error(`Cannot read signing key ${keyPath}\n${err.message}`);
  console.error('Run: node licensing/keygen.mjs');
  process.exit(1);
}

const days = dayArgIndex === -1 ? Number(customer.renewDays ?? 14) : Number(args[dayArgIndex + 1]);
if (!Number.isFinite(days) || days <= 0 || days > 3650) {
  console.error(`--days must be a positive number of days under 3650, got: ${days}`);
  process.exit(1);
}

const now = new Date();
const validUntil = new Date(now.getTime() + days * 86_400_000);

const payload = {
  v: 1,
  product: customer.product ?? 'ecoline-studio',
  licenseId: customer.licenseId ?? customerId,
  customer: customer.customer ?? customerId,
  // "active" = the app runs. "revoked" = the app locks on the next refresh,
  // without waiting for validUntil. Use --revoke only with contractual grounds.
  status: revoke ? 'revoked' : 'active',
  seats: Number(customer.seats ?? 1),
  issuedAt: now.toISOString(),
  validUntil: validUntil.toISOString(),
  // Extra days the app keeps working after validUntil when it cannot reach the
  // refresh URL at all. Protects the customer from a bad connection, not from
  // non-payment: once a refresh succeeds and says revoked, grace does not apply.
  offlineGraceDays: Number(customer.offlineGraceDays ?? 7),
  notes: customer.notes ?? '',
};

const payloadJson = JSON.stringify(payload);
const payloadBytes = Buffer.from(payloadJson, 'utf8');
const signature = edSign(null, payloadBytes, privateKey);

const token = `${payloadBytes.toString('base64url')}.${signature.toString('base64url')}`;
const document = { token, payload };
const serialized = `${JSON.stringify(document, null, 2)}\n`;

if (printOnly) {
  process.stdout.write(serialized);
} else {
  mkdirSync(dirname(outPath), { recursive: true });
  writeFileSync(outPath, serialized);
  console.log(`wrote  ${outPath}`);
}

console.log(`license   ${payload.licenseId}  (${payload.customer})`);
console.log(`status    ${payload.status}`);
console.log(`valid to  ${payload.validUntil}  (+${payload.offlineGraceDays}d offline grace)`);
if (revoke) {
  console.log('');
  console.log('REVOKED token. Publishing it locks the app on the customer\'s next refresh.');
  console.log('Check the contract gives you notice-and-suspension grounds before you publish it.');
} else {
  console.log('');
  console.log(`Publish it:  node licensing/publish.mjs ${customerId}`);
}

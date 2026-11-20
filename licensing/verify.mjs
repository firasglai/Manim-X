#!/usr/bin/env node
// Verify a token exactly the way the Rust host will, so you can test the whole
// flow before building the app.
//
//   node licensing/verify.mjs out/acme.json
//   node licensing/verify.mjs https://ecoline-licence.firas-dev.workers.dev/l/ECO-0001
//   node licensing/verify.mjs --token <token> [--now 2027-01-05]
//
// Exit code 0 = the app would run. Exit code 1 = the app would lock, and the
// last line says why. The Rust implementation must agree with this script case
// for case; it is the oracle its tests are written against.

import { verify as edVerify, createPublicKey } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));

function lock(message) {
  console.error(`LOCK  ${message}`);
  // Set the code rather than calling process.exit(): on Windows, exiting while
  // an undici fetch handle is still open aborts in libuv and loses the code.
  process.exitCode = 1;
}

function usage(message) {
  console.error(message);
  console.error('usage: node licensing/verify.mjs <file|url> | --token <token> [--now <iso-date>]');
  process.exitCode = 2;
}

async function readToken(args) {
  const tokenFlag = args.indexOf('--token');
  const nowFlag = args.indexOf('--now');

  // Indices consumed as flag values, so they are not mistaken for the source.
  const consumed = new Set();
  if (tokenFlag !== -1) consumed.add(tokenFlag + 1);
  if (nowFlag !== -1) consumed.add(nowFlag + 1);
  const source = args.find((a, i) => !a.startsWith('-') && !consumed.has(i));

  if (tokenFlag !== -1) {
    const token = args[tokenFlag + 1];
    if (!token) return { error: '--token needs a value', usage: true };
    return { token };
  }
  if (!source) return { error: 'nothing to verify', usage: true };

  if (/^https?:\/\//.test(source)) {
    let response;
    try {
      response = await fetch(source);
    } catch (err) {
      // A refresh that cannot reach the endpoint is NOT a lock: the real app
      // keeps its cached token and retries. Reported separately for that reason.
      return { error: `cannot reach ${source} (${err.message}) — the app would keep its cached token`, offline: true };
    }
    if (!response.ok) {
      if (response.status === 404) {
        return { error: `refresh URL returned HTTP 404 — no licence published for this id` };
      }
      return { error: `refresh URL returned HTTP ${response.status}` };
    }
    const body = await response.json();
    if (typeof body?.token !== 'string') return { error: 'response has no "token" string' };
    return { token: body.token };
  }

  let parsed;
  try {
    parsed = JSON.parse(readFileSync(resolve(process.cwd(), source), 'utf8'));
  } catch (err) {
    return { error: `cannot read ${source} (${err.message})`, usage: true };
  }
  if (typeof parsed?.token !== 'string') return { error: `${source} has no "token" string`, usage: true };
  return { token: parsed.token };
}

const args = process.argv.slice(2);

const nowFlag = args.indexOf('--now');
const now = nowFlag === -1 ? new Date() : new Date(args[nowFlag + 1]);
if (Number.isNaN(now.getTime())) {
  usage(`--now is not a date: ${args[nowFlag + 1]}`);
  process.exit(2);
}

const read = await readToken(args);
if (read.error) {
  if (read.usage) usage(read.error);
  else lock(read.error);
  process.exitCode = read.usage ? 2 : 1;
} else {
  verifyToken(read.token);
}

function verifyToken(token) {
  const parts = token.split('.');
  if (parts.length !== 2 || !parts[0] || !parts[1]) {
    lock('malformed token (expected "<payload>.<signature>")');
    return;
  }

  const publicKey = createPublicKey(readFileSync(resolve(here, 'keys', 'signing.public.pem'), 'utf8'));
  const payloadBytes = Buffer.from(parts[0], 'base64url');
  const signature = Buffer.from(parts[1], 'base64url');

  // Check the signature over the raw payload bytes BEFORE reading any field.
  // Nothing inside an unverified payload may influence a decision, or be printed
  // as though it were established fact.
  if (!edVerify(null, payloadBytes, publicKey, signature)) {
    lock('signature does not verify against the embedded public key — token forged, corrupted, or signed by a different key');
    return;
  }

  let payload;
  try {
    payload = JSON.parse(payloadBytes.toString('utf8'));
  } catch (err) {
    lock(`signed payload is not valid JSON (${err.message})`);
    return;
  }

  console.log(`signature OK   ${payload.licenseId} / ${payload.customer}`);
  console.log(`status         ${payload.status}`);
  console.log(`valid until    ${payload.validUntil}`);
  console.log(`checked at     ${now.toISOString()}`);

  if (payload.v !== 1) {
    lock(`unknown token version ${payload.v} — this build cannot read it`);
    return;
  }
  if (payload.status !== 'active') {
    lock(`status is "${payload.status}"`);
    return;
  }

  const validUntil = new Date(payload.validUntil);
  if (Number.isNaN(validUntil.getTime())) {
    lock(`validUntil is not a date: ${payload.validUntil}`);
    return;
  }

  const graceMs = Number(payload.offlineGraceDays ?? 0) * 86_400_000;
  if (now > new Date(validUntil.getTime() + graceMs)) {
    lock('past validUntil plus offline grace');
    return;
  }
  if (now > validUntil) {
    console.log('RUN   expired but inside offline grace — app runs and warns');
    return;
  }

  const daysLeft = Math.floor((validUntil.getTime() - now.getTime()) / 86_400_000);
  console.log(`RUN   ${daysLeft} day(s) left${daysLeft <= 7 ? ' — app shows the renewal warning' : ''}`);
}

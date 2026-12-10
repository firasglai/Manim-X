# Licensing

Offline-verifiable licences for Ecoline Studio. No login, no accounts, no database
of users, no server of yours to run.

How it works in one paragraph: you sign a small JSON payload on your own machine
with an Ed25519 private key. The app ships with only the matching **public** key
built into the Rust host, so it can verify a licence with no network at all. The
signed token carries a `validUntil` two weeks out. The app quietly re-fetches
its token every few days from a Cloudflare Worker. Renewing means signing a new
token with a later date and publishing it. Suspending means not publishing one —
or publishing one with `status: "revoked"` to lock sooner.

## Files

| Path | What it is |
|---|---|
| `keygen.mjs` | Makes the signing keypair. Run once, ever. |
| `sign-license.mjs` | Signs or renews one customer's token. |
| `verify.mjs` | Verifies a token the same way the Rust host will — use it to test. |
| `publish.mjs` | Pushes a signed token to the Worker's KV store. |
| `customers/<id>.json` | The customer record you edit by hand. Committed. |
| `out/<id>.json` | The signed token. Gitignored — regenerate any time. |
| `keys/signing.private.pem` | **Gitignored. Back it up. Losing it means re-releasing the app.** |
| `keys/signing.public.pem` | Safe to commit. Goes into the Rust host. |
| `worker/` | The Cloudflare Worker that serves tokens. Holds no key. |

## Deployed endpoint

The licence server is live:

```
https://ecoline-licence.firas-dev.workers.dev/l/<licenseId>     the app's refresh call
https://ecoline-licence.firas-dev.workers.dev/health            liveness
```

Account `0fb8cbc9ca483f6914c69925c81d0056` (glaifiras44@gmail.com), Worker
`ecoline-licence`, KV namespace `LICENSES` id `f38076d7d76449feb457fafa0e6edbc3`.
That `/l/<licenseId>` URL is what gets baked into the Rust host as the refresh
endpoint. React never sees it.

## One-time setup

Already done for the account above — this section is for rebuilding it from
scratch or moving to another account.

```powershell
node licensing/keygen.mjs
```

It prints the line to paste into the Rust host:

```rust
const LICENSE_PUBLIC_KEY_B64: &str = "...";
```

Then the Worker:

```powershell
npx wrangler login
npx wrangler kv namespace create LICENSES   # paste the printed id into worker/wrangler.jsonc
cd licensing/worker
npx wrangler deploy
```

Note the deployed host — that URL is baked into the app as the refresh endpoint.

## Adding a customer

```powershell
cp licensing/customers/example.json licensing/customers/acme.json
# edit licenseId, customer, renewDays, offlineGraceDays
node licensing/sign-license.mjs acme
node licensing/publish.mjs acme
node licensing/verify.mjs https://ecoline-licence.firas-dev.workers.dev/l/ECO-0001
```

## Renewal, on payment (every two weeks)

```powershell
node licensing/sign-license.mjs acme --days 14
node licensing/publish.mjs acme
```

That is the whole "admin panel": one command per paid period. The window is 14 days
for now, deliberately short while nothing is agreed with the client, because it keeps
the lock latency low. Widen `renewDays` once terms are signed. Your record of who
is current is `licensing/out/` plus the KV store.

## Suspending

Read this part before you use it.

**Soft route — just stop renewing.** Do nothing. The current token expires on its
own date, the offline grace runs out, and the app locks. Slowest, and the one
least likely to cause an argument, because nothing was taken away — a licence
simply lapsed.

**Hard route — publish a revocation.**

```powershell
node licensing/sign-license.mjs acme --revoke
node licensing/publish.mjs acme
```

The app locks on its next successful refresh, within a few days, regardless of
`validUntil`.

> **Before revoking:** cutting off software a business runs in production without
> contractual grounds can expose you to a claim and will end the relationship.
> The agreement must already contain a payment schedule, a suspension clause with
> a stated notice period in writing, and the in-app warning before lapse. Send the
> notice, let it run, then revoke. The notice is also what makes the lock look
> fair rather than like sabotage.

To reinstate, sign a normal token and publish it. Nothing is destroyed.

## Token format

```
<base64url(payloadJson)>.<base64url(ed25519Signature)>
```

The signature covers the payload bytes exactly as they appear in part 1. A
verifier decodes part 1, checks part 2 over those same bytes, and only then reads
the fields. Payload:

```json
{
  "v": 1,
  "product": "ecoline-studio",
  "licenseId": "ECO-0001",
  "customer": "Example Client Ltd",
  "status": "active",
  "seats": 1,
  "issuedAt": "2026-11-20T12:00:00.000Z",
  "validUntil": "2026-12-04T12:00:00.000Z",
  "offlineGraceDays": 7,
  "notes": ""
}
```

## What the app must do (not built yet)

1. Verify the stored token against the embedded public key on startup. No network.
2. Refresh from `https://<worker-host>/l/<licenseId>` every few days in the
   background. Keep the old token if the fetch fails.
3. Run when `status == "active"` and `now <= validUntil`. Run and warn inside
   `offlineGraceDays` past it. Lock otherwise.
4. Store the highest `issuedAt`/`validUntil` it has ever seen and refuse to accept
   a token that goes backwards, so rolling the system clock back does not extend a
   licence or revive a revoked one.
5. Enforce in Rust, not React. React can only draw the lock screen; the gate is
   the host refusing to spawn the agent and rejecting the render, planning, export
   and sequence commands.

## Honest limits

- **Source code defeats this entirely.** Anyone holding the repository deletes the
  check and rebuilds. So this only applies to the licensed track, where the client
  gets the compiled installer and you keep the source. On a buy-out, take payment
  first and ship a licence-free build — do not bother with a kill switch.
- **Do not put the check in the Python worker.** It ships as readable `.py` files.
  Rust is compiled and takes real effort to patch; a determined reverse engineer
  still can. This is a deterrent against a client who is behind on payment, not
  protection against a pirate.
- **Lock latency is up to `validUntil` plus grace** for the soft route, or one
  refresh interval for a revocation. Shortening `renewDays` tightens it but
  requires the client online more often. At 14 days plus 7 days grace, the client must
  come online at least once every three weeks or the app locks on them.
- **The contract does the real work.** The code only makes the contract's
  suspension clause operable.

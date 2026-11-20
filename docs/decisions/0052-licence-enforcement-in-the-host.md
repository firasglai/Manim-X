# 0052: Licence enforcement in the Tauri host, by signed offline-verifiable token

Date: 2026-11-20

Status: implemented; checks pass. No installed-build acceptance yet, and distribution remains blocked by Decision 0036.

Requirements: deviates from PRD section 7, which lists auth, accounts and billing as MVP non-goals. Touches NFR-01 (local-first, no cloud dependency), the architecture boundary on host-owned state, and ENG-01/ENG-04 indirectly, since the gate sits in front of agent startup.

## Decision

The application refuses to do work without a valid licence. A licence is an Ed25519-signed token minted by `licensing/sign-license.mjs` on the owner's machine. Only the 32-byte public key is compiled into the host, as a constant in `license.rs`, so an installed build can verify a licence with no network and cannot mint one.

The token is `base64url(payloadJson).base64url(signature)`, the signature covering the payload bytes exactly as encoded. The signature is checked **before** the JSON is deserialized, so an unverified payload never reaches a decision or a log line. The payload carries `v`, `product`, `licenseId`, `customer`, `status`, `issuedAt`, `validUntil` and `offlineGraceDays`.

Verdicts are three: runs, runs-and-warns inside the offline grace window, or locked with a reason written for a person. A token is locked for an unknown format version, a different product, a non-`active` status, an unreadable date, or expiry past `validUntil` plus grace.

**The gate is `license::require_licensed`, called from `AgentManager::start`.** Every command that needs the agent starts it if it is not running, so one check covers the whole command surface without annotating ninety commands. Scene code only ever executes in the Manim subprocess the agent spawns, so a refused agent is a refused application. The React lock screen is presentation; deleting it would make the application look available and still do nothing.

Three commands are exposed: read the status, install a pasted token for a machine with no network, and refresh now. None of them exposes the refresh URL, the store path, the key or the token.

Renewal is pull-based. The host fetches `GET <endpoint>/l/<licenseId>` in a background thread at startup. A failed fetch is silent and keeps the cached token: an unreachable endpoint must not stop someone working. A fetched token is verified before it is stored, so an endpoint serving rubbish cannot overwrite a good licence.

Rollback is guarded by a persisted watermark of the highest `issuedAt` and `validUntil` ever accepted, plus the latest wall-clock time observed while running. A token may only move these forward, and a clock found behind the last recorded run locks. This stops both a system-clock rollback and a replay of a superseded token.

An installer may bundle a first-run licence at `licensing/bundle/licence.json`, published as a resource. It carries no authority of its own: it is verified like any other token and replaced by the first successful refresh.

## Reason

The commercial arrangement for this build is a licensed track: the client receives a compiled installer, the owner keeps the source, and the licence is renewed on payment. That needs a mechanism that can stop renewing.

Accounts and hosted auth (Clerk, Better Auth) were rejected. They answer "who is this user", not "has this client paid", so the paid/unpaid logic would still have to be written; they add a cloud dependency and a login to a product that is local-first and offline by design; and one of them needs a server and database for a single client.

Enforcement is in Rust and not in Python or React for one reason: the renderer agent ships as readable `.py` files and the frontend ships as a readable bundle. Rust is compiled and takes real effort to patch.

## Limits, stated plainly

- **Source code defeats this completely.** Anyone holding the repository deletes the check and rebuilds. It therefore applies only to the licensed track. On a buy-out, payment is taken first and a licence-free build is shipped.
- It is a deterrent against a client who is behind on payment, not protection against a determined reverse engineer.
- Lock latency is the remaining token lifetime plus grace for a lapse, or one refresh interval for a revocation.
- **The contract does the work the code cannot.** Suspending software a business runs in production without contractual grounds invites a claim and ends the relationship. The agreement must carry a payment schedule, a suspension clause with a stated written-notice period, and the in-app warning before lapse.

## Verification boundary

Sixteen Rust unit tests cover: the compiled-in key parsing; active inside the window; expired inside grace; expired past grace; revoked before expiry; unknown format version; wrong product; a clock behind the last run; replay of a superseded token; a forged zero signature; malformed tokens; and watermark monotonicity.

Three of them run a **real token signed by the real key** (`ECO-FIXTURE`, never published) and assert the same decisions `licensing/verify.mjs` reports for it, including the grace boundary to the second and a single flipped byte invalidating the token. `verify.mjs` is the oracle: the two implementations are required to agree case for case, and the fixture is what keeps them from drifting.

The live endpoint was exercised end to end by hand: sign, publish, fetch, verify; then revoke, publish, re-verify. Both behaved as specified.

Not verified: no installed build has been run against the gate, no lock screen has been seen on a client machine, and the background refresh has not been observed over a real network interruption.

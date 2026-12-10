//! Licence verification.
//!
//! A licence is an Ed25519-signed token produced by `licensing/sign-license.mjs`
//! on the author's machine. Only the public key is compiled in here, so this
//! side can verify a licence with no network and cannot mint one.
//!
//! Token wire format, one line:
//!
//! ```text
//! <base64url(payloadJson)>.<base64url(signature)>
//! ```
//!
//! The signature covers the payload bytes exactly as they appear in part one.
//! Nothing inside an unverified payload may influence a decision, so the
//! signature is checked before the JSON is parsed, let alone read.
//!
//! `licensing/verify.mjs` is the oracle for this module: the two must agree
//! case for case, and the tests at the bottom mirror its matrix.

use base64::Engine as _;
use ed25519_dalek::{Signature, VerifyingKey};
use serde::{Deserialize, Serialize};
use std::{
    fs,
    path::{Path, PathBuf},
    sync::Mutex,
    time::Duration,
};

/// Printed by `node licensing/keygen.mjs`. Rotating it invalidates every issued
/// licence and requires a new release, which is why it is a constant and not a
/// setting.
const LICENSE_PUBLIC_KEY_B64: &str = "H+cV6eBq1B3aD8sJLFWd0U10k8L2fi4wPpesIOO/KNc=";

/// Where a token is refreshed from. The licence id is appended. This is host
/// state: the frontend never learns it, in keeping with the IDs-only boundary.
const REFRESH_BASE: &str = "https://ecoline-licence.firas-dev.workers.dev/l";

/// The only payload version this build understands.
const SUPPORTED_VERSION: u32 = 1;

/// Product this build accepts a licence for. A token minted for something else
/// is as invalid as one signed by the wrong key.
const EXPECTED_PRODUCT: &str = "ecoline-studio";

const REFRESH_TIMEOUT: Duration = Duration::from_secs(20);

/// The signed body of a licence. Field names match the JSON the signer writes;
/// unknown fields are tolerated so a later signer can add some without
/// stranding installed builds.
#[derive(Debug, Clone, Deserialize)]
pub struct LicensePayload {
    pub v: u32,
    pub product: String,
    #[serde(rename = "licenseId")]
    pub license_id: String,
    pub customer: String,
    pub status: String,
    #[serde(rename = "issuedAt")]
    pub issued_at: String,
    #[serde(rename = "validUntil")]
    pub valid_until: String,
    #[serde(rename = "offlineGraceDays", default)]
    pub offline_grace_days: i64,
}

/// What the host does about a licence. `Grace` still runs: an unreachable
/// endpoint must not stop someone working.
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
#[serde(
    tag = "state",
    rename_all = "camelCase",
    rename_all_fields = "camelCase"
)]
pub enum Verdict {
    /// Runs normally. `days_left` drives the renewal banner.
    Licensed { days_left: i64 },
    /// Past `validUntil` but inside the offline grace window. Runs, and warns.
    Grace { days_left: i64 },
    /// Refuses to work. `reason` is shown verbatim on the lock screen.
    Locked { reason: String },
}

impl Verdict {
    pub fn runs(&self) -> bool {
        !matches!(self, Verdict::Locked { .. })
    }

    fn locked(reason: impl Into<String>) -> Self {
        Verdict::Locked {
            reason: reason.into(),
        }
    }
}

/// The highest instants this installation has ever accepted. Persisted so that
/// winding the system clock back cannot extend a licence or revive a revoked
/// one: a token may only move these forward.
#[derive(Debug, Clone, Default, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct Watermark {
    /// Highest `issuedAt` accepted, RFC 3339.
    #[serde(default)]
    pub issued_at: Option<String>,
    /// Highest `validUntil` accepted, RFC 3339.
    #[serde(default)]
    pub valid_until: Option<String>,
    /// Latest wall-clock time observed while running, RFC 3339. A clock found
    /// behind this is being wound back.
    #[serde(default)]
    pub last_seen: Option<String>,
}

/// What is written to `licence.json` in the app data directory.
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct Store {
    #[serde(default)]
    pub token: Option<String>,
    #[serde(default)]
    pub watermark: Watermark,
}

/// What the frontend is told. Deliberately thin: no refresh URL, no paths, no
/// key material, and no token.
#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct LicenseStatus {
    #[serde(flatten)]
    pub verdict: Verdict,
    pub customer: Option<String>,
    pub license_id: Option<String>,
    pub valid_until: Option<String>,
}

/// Managed state. Holds the last computed verdict so a locked host can answer
/// every gated command without re-reading the disk each time.
#[derive(Debug, Default)]
pub struct LicenseGate {
    inner: Mutex<Option<LicenseStatus>>,
}

impl LicenseGate {
    pub fn cached(&self) -> Option<LicenseStatus> {
        self.inner.lock().ok().and_then(|held| held.clone())
    }

    pub fn set(&self, status: LicenseStatus) {
        if let Ok(mut held) = self.inner.lock() {
            *held = Some(status);
        }
    }
}

pub fn store_file(app_data_dir: &Path) -> PathBuf {
    app_data_dir.join("licence.json")
}

fn parse_time(value: &str) -> Option<chrono::DateTime<chrono::Utc>> {
    chrono::DateTime::parse_from_rfc3339(value)
        .ok()
        .map(|parsed| parsed.with_timezone(&chrono::Utc))
}

fn verifying_key() -> Result<VerifyingKey, String> {
    let raw = base64::engine::general_purpose::STANDARD
        .decode(LICENSE_PUBLIC_KEY_B64)
        .map_err(|error| format!("embedded licence key is not valid base64: {error}"))?;
    let bytes: [u8; 32] = raw
        .try_into()
        .map_err(|_| "embedded licence key is not 32 bytes".to_owned())?;
    VerifyingKey::from_bytes(&bytes)
        .map_err(|error| format!("embedded licence key is not a valid Ed25519 key: {error}"))
}

/// Verify a token's signature and return its payload. Returns `Err` with a
/// message fit for the lock screen if anything at all is wrong.
///
/// This is the only path by which a payload becomes readable. It parses the
/// JSON **after** the signature check so that a forged payload is never
/// deserialized, let alone trusted.
pub fn verify_token(token: &str) -> Result<LicensePayload, String> {
    let mut parts = token.trim().split('.');
    let (Some(payload_part), Some(signature_part), None) =
        (parts.next(), parts.next(), parts.next())
    else {
        return Err("Licence is malformed.".to_owned());
    };
    if payload_part.is_empty() || signature_part.is_empty() {
        return Err("Licence is malformed.".to_owned());
    }

    let engine = base64::engine::general_purpose::URL_SAFE_NO_PAD;
    let payload_bytes = engine
        .decode(payload_part)
        .map_err(|_| "Licence is malformed.".to_owned())?;
    let signature_bytes = engine
        .decode(signature_part)
        .map_err(|_| "Licence is malformed.".to_owned())?;
    let signature_bytes: [u8; 64] = signature_bytes
        .try_into()
        .map_err(|_| "Licence is malformed.".to_owned())?;

    let key = verifying_key()?;
    // `verify_strict` rejects weak and small-order keys and non-canonical
    // encodings, which `verify` tolerates.
    key.verify_strict(&payload_bytes, &Signature::from_bytes(&signature_bytes))
        .map_err(|_| "Licence signature is not valid for this application.".to_owned())?;

    serde_json::from_slice::<LicensePayload>(&payload_bytes)
        .map_err(|error| format!("Licence contents could not be read: {error}"))
}

/// Decide what to do, given a verified payload, the current time and the
/// watermark this installation has recorded. Pure: no clock, no disk, no
/// network, so the tests can drive every branch.
pub fn decide(
    payload: &LicensePayload,
    now: chrono::DateTime<chrono::Utc>,
    watermark: &Watermark,
) -> Verdict {
    if payload.v != SUPPORTED_VERSION {
        return Verdict::locked(format!(
            "This licence needs a newer version of the application (licence format {}).",
            payload.v
        ));
    }
    if payload.product != EXPECTED_PRODUCT {
        return Verdict::locked("This licence was issued for a different product.");
    }
    if payload.status != "active" {
        return Verdict::locked(
            "This licence has been suspended. Contact the supplier to reactivate it.",
        );
    }

    let Some(valid_until) = parse_time(&payload.valid_until) else {
        return Verdict::locked("Licence expiry date could not be read.");
    };
    let Some(issued_at) = parse_time(&payload.issued_at) else {
        return Verdict::locked("Licence issue date could not be read.");
    };

    // Rollback guards. A token that moves either watermark backwards is older
    // than one already accepted, so accepting it would undo a renewal or a
    // revocation.
    if let Some(seen) = watermark.issued_at.as_deref().and_then(parse_time) {
        if issued_at < seen {
            return Verdict::locked("This licence is older than one already installed.");
        }
    }
    if let Some(seen) = watermark.valid_until.as_deref().and_then(parse_time) {
        if valid_until < seen {
            return Verdict::locked("This licence expires earlier than one already installed.");
        }
    }
    // And a clock found behind the last time the app ran is being wound back.
    if let Some(seen) = watermark.last_seen.as_deref().and_then(parse_time) {
        if now < seen {
            return Verdict::locked(
                "The system clock is behind the last recorded run. Correct the date and try again.",
            );
        }
    }

    let grace = chrono::Duration::days(payload.offline_grace_days.max(0));
    let hard_stop = valid_until + grace;
    if now > hard_stop {
        return Verdict::locked("This licence has expired. Contact the supplier to renew it.");
    }

    // Truncating division: 23 hours left reads as "0 days left", which is the
    // honest thing to show someone on their last day.
    let days_left = (valid_until - now).num_days();
    if now > valid_until {
        Verdict::Grace {
            days_left: (hard_stop - now).num_days(),
        }
    } else {
        Verdict::Licensed { days_left }
    }
}

/// Fold an accepted payload into the watermark. Only ever moves it forward.
pub fn advance(
    watermark: &mut Watermark,
    payload: &LicensePayload,
    now: chrono::DateTime<chrono::Utc>,
) {
    let forward = |held: &mut Option<String>, candidate: &str| {
        let Some(incoming) = parse_time(candidate) else {
            return;
        };
        let keep = match held.as_deref().and_then(parse_time) {
            Some(current) => incoming > current,
            None => true,
        };
        if keep {
            *held = Some(incoming.to_rfc3339());
        }
    };
    forward(&mut watermark.issued_at, &payload.issued_at);
    forward(&mut watermark.valid_until, &payload.valid_until);

    let advance_seen = match watermark.last_seen.as_deref().and_then(parse_time) {
        Some(current) => now > current,
        None => true,
    };
    if advance_seen {
        watermark.last_seen = Some(now.to_rfc3339());
    }
}

pub fn load_store(file: &Path) -> Store {
    fs::read_to_string(file)
        .ok()
        .and_then(|raw| serde_json::from_str::<Store>(&raw).ok())
        .unwrap_or_default()
}

pub fn save_store(file: &Path, store: &Store) -> Result<(), String> {
    if let Some(parent) = file.parent() {
        fs::create_dir_all(parent).map_err(|error| error.to_string())?;
    }
    let serialized = serde_json::to_string_pretty(store).map_err(|error| error.to_string())?;
    fs::write(file, serialized).map_err(|error| error.to_string())
}

/// Evaluate the stored token and record the outcome. Writes the watermark back
/// when a token is accepted, so the rollback guards survive a restart.
pub fn evaluate(file: &Path) -> LicenseStatus {
    let mut store = load_store(file);
    let now = chrono::Utc::now();

    let Some(token) = store.token.clone() else {
        return LicenseStatus {
            verdict: Verdict::locked("No licence is installed."),
            customer: None,
            license_id: None,
            valid_until: None,
        };
    };

    match verify_token(&token) {
        Err(reason) => LicenseStatus {
            verdict: Verdict::locked(reason),
            customer: None,
            license_id: None,
            valid_until: None,
        },
        Ok(payload) => {
            let verdict = decide(&payload, now, &store.watermark);
            if verdict.runs() {
                advance(&mut store.watermark, &payload, now);
                // A failed write is not a reason to refuse to run; it only
                // means the rollback guard does not tighten this time.
                let _ = save_store(file, &store);
            }
            LicenseStatus {
                verdict,
                customer: Some(payload.customer),
                license_id: Some(payload.license_id),
                valid_until: Some(payload.valid_until),
            }
        }
    }
}

/// Seed an empty store from a bundled token.
///
/// Unlike `install_token` this stores a token that verifies but has already
/// lapsed, and that is the whole point. An installer is built once and run
/// whenever the client gets round to it, which can easily be after a 14-day
/// licence has expired. Refusing a lapsed token would leave the store empty,
/// and with no stored token there is no licence id, so the background refresh
/// has nothing to ask for and cannot renew. The client would sit on the lock
/// screen with no route back but a manual paste.
///
/// Storing it instead keeps the licence id, so the refresh renews and the app
/// unlocks by itself. The signature is still required, so a tampered resource
/// cannot seed anything, and `evaluate` still decides whether it may run — a
/// lapsed token stays locked until a renewal actually arrives.
fn seed_token(file: &Path, token: &str) -> Result<(), String> {
    // Signature first: an unverified token is not stored at all.
    verify_token(token)?;
    let mut store = load_store(file);
    if store.token.is_some() {
        return Ok(());
    }
    store.token = Some(token.trim().to_owned());
    // The watermark is deliberately left alone. It advances in `evaluate`, and
    // only for a token that is actually allowed to run.
    save_store(file, &store)
}

/// Install a token supplied by hand, for an offline machine. Rejected unless it
/// verifies and would actually run, so a paste cannot lock a working install.
pub fn install_token(file: &Path, token: &str) -> Result<LicenseStatus, String> {
    let payload = verify_token(token)?;
    let mut store = load_store(file);
    let now = chrono::Utc::now();
    let verdict = decide(&payload, now, &store.watermark);
    if let Verdict::Locked { reason } = &verdict {
        return Err(reason.clone());
    }
    advance(&mut store.watermark, &payload, now);
    store.token = Some(token.trim().to_owned());
    save_store(file, &store)?;
    Ok(LicenseStatus {
        verdict,
        customer: Some(payload.customer),
        license_id: Some(payload.license_id),
        valid_until: Some(payload.valid_until),
    })
}

/// Fetch a fresh token for `license_id` and store it if it is better than what
/// is held. A network failure is not an error the user sees: the cached token
/// keeps working until its grace window runs out.
pub fn refresh(file: &Path, license_id: &str) -> Result<(), String> {
    let url = format!("{REFRESH_BASE}/{license_id}");
    let client = reqwest::blocking::Client::builder()
        .timeout(REFRESH_TIMEOUT)
        // The licence endpoint is the author's own Worker and is not told who
        // is asking beyond the licence id already in the path.
        .user_agent("educational-video-studio-licence/1")
        .build()
        .map_err(|error| error.to_string())?;

    let response = client.get(&url).send().map_err(|error| error.to_string())?;
    if !response.status().is_success() {
        return Err(format!("licence endpoint returned {}", response.status()));
    }

    #[derive(Deserialize)]
    struct Body {
        token: String,
    }
    let raw = response.text().map_err(|error| error.to_string())?;
    let body: Body = serde_json::from_str(&raw).map_err(|error| error.to_string())?;

    // Verify before storing. An endpoint that serves rubbish must not be able
    // to overwrite a good cached token.
    let payload = verify_token(&body.token)?;
    if payload.license_id != license_id {
        return Err("licence endpoint returned a token for a different licence".to_owned());
    }

    let mut store = load_store(file);
    let now = chrono::Utc::now();
    // A revocation must land even though it does not "run": that is the whole
    // point of the kill switch. What is rejected is only a token that moves the
    // watermark backwards, which `decide` reports as an older licence.
    let verdict = decide(&payload, now, &store.watermark);
    let stale = matches!(&verdict, Verdict::Locked { reason }
        if reason.starts_with("This licence is older")
            || reason.starts_with("This licence expires earlier"));
    if stale {
        return Err("licence endpoint returned an older token than the one installed".to_owned());
    }

    if verdict.runs() {
        advance(&mut store.watermark, &payload, now);
    }
    store.token = Some(body.token);
    save_store(file, &store)
}

// ---------------------------------------------------------------------------
// Host wiring
// ---------------------------------------------------------------------------

use tauri::{AppHandle, Manager};

/// Resolve the store path for this installation. Host state: the frontend never
/// receives it.
fn store_path(app: &AppHandle) -> Result<PathBuf, String> {
    app.path()
        .app_data_dir()
        .map(|dir| store_file(&dir))
        .map_err(|error| error.to_string())
}

/// A token shipped inside the installer, so a client's first run needs no
/// activation step. It is only a starting point: the refresh replaces it, and
/// it carries no authority the signature does not give it.
fn bundled_token(app: &AppHandle) -> Option<String> {
    let path = app
        .path()
        .resolve("licence/licence.json", tauri::path::BaseDirectory::Resource)
        .ok()?;
    let raw = fs::read_to_string(path).ok()?;
    let parsed: Store = serde_json::from_str(&raw).ok()?;
    parsed.token
}

/// Current status, seeding the store from the bundled token on a first run.
pub fn status(app: &AppHandle) -> LicenseStatus {
    let Ok(file) = store_path(app) else {
        return LicenseStatus {
            verdict: Verdict::locked("Licence storage is unavailable."),
            customer: None,
            license_id: None,
            valid_until: None,
        };
    };

    if load_store(&file).token.is_none() {
        if let Some(token) = bundled_token(app) {
            let _ = seed_token(&file, &token);
        }
    }

    let status = evaluate(&file);
    app.state::<LicenseGate>().set(status.clone());
    status
}

/// The gate. `Err` is surfaced to the caller as the command's error, which the
/// frontend already renders.
pub fn require_licensed(app: &AppHandle) -> Result<(), String> {
    let gate = app.state::<LicenseGate>();
    // A cached verdict is used only while it still runs. A locked verdict is
    // re-evaluated so that pasting or refreshing a licence takes effect without
    // a restart.
    if let Some(cached) = gate.cached() {
        if cached.verdict.runs() {
            return Ok(());
        }
    }
    match status(app).verdict {
        Verdict::Locked { reason } => Err(reason),
        _ => Ok(()),
    }
}

/// Refresh in the background, once at startup. Failure is silent by design: an
/// offline machine keeps its cached token until the grace window runs out.
pub fn spawn_refresh(app: AppHandle) {
    std::thread::spawn(move || {
        let Ok(file) = store_path(&app) else { return };
        let Some(license_id) = load_store(&file)
            .token
            .as_deref()
            .and_then(|token| verify_token(token).ok())
            .map(|payload| payload.license_id)
        else {
            return;
        };
        if refresh(&file, &license_id).is_ok() {
            // Re-evaluate so a revocation or renewal fetched here takes effect
            // in this session rather than on the next launch.
            let _ = status(&app);
        }
    });
}

#[tauri::command]
pub fn get_license_status(app: AppHandle) -> LicenseStatus {
    status(&app)
}

/// Install a token pasted by hand, for a machine with no network.
#[tauri::command]
pub fn activate_license(app: AppHandle, token: String) -> Result<LicenseStatus, String> {
    let file = store_path(&app)?;
    let installed = install_token(&file, &token)?;
    app.state::<LicenseGate>().set(installed.clone());
    Ok(installed)
}

/// Ask the endpoint for a fresh token now, for the "retry" button on the lock
/// screen. Unlike the startup refresh, this one reports why it failed.
#[tauri::command]
pub fn refresh_license(app: AppHandle) -> Result<LicenseStatus, String> {
    let file = store_path(&app)?;
    let license_id = load_store(&file)
        .token
        .as_deref()
        .and_then(|token| verify_token(token).ok())
        .map(|payload| payload.license_id)
        .ok_or_else(|| "No licence is installed to refresh.".to_owned())?;
    refresh(&file, &license_id)?;
    Ok(status(&app))
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Mirrors `licensing/customers/example.json` as the signer would emit it.
    fn payload(status: &str, issued: &str, valid: &str) -> LicensePayload {
        LicensePayload {
            v: 1,
            product: EXPECTED_PRODUCT.to_owned(),
            license_id: "ECO-0001".to_owned(),
            customer: "Zein".to_owned(),
            status: status.to_owned(),
            issued_at: issued.to_owned(),
            valid_until: valid.to_owned(),
            offline_grace_days: 7,
        }
    }

    fn at(value: &str) -> chrono::DateTime<chrono::Utc> {
        parse_time(value).expect("test timestamp parses")
    }

    /// A real token, produced by `licensing/sign-license.mjs` with the real
    /// signing key for licence `ECO-FIXTURE` (never published). It proves the
    /// signer and this verifier agree about the wire format, which no
    /// hand-written payload can. Its window is fixed, so the test is stable:
    /// issued 2026-11-20T14:06:55.395Z, valid until 2026-12-04T14:06:55.395Z,
    /// 7 days grace.
    const FIXTURE_TOKEN: &str = concat!(
        "eyJ2IjoxLCJwcm9kdWN0IjoiZWNvbGluZS1zdHVkaW8iLCJsaWNlbnNlSWQiOiJFQ08tRklYVFVSRSIsImN1",
        "c3RvbWVyIjoiVGVzdCBmaXh0dXJlIiwic3RhdHVzIjoiYWN0aXZlIiwic2VhdHMiOjEsImlzc3VlZEF0Ijoi",
        "MjAyNi0xMS0yMFQxNDowNjo1NS4zOTVaIiwidmFsaWRVbnRpbCI6IjIwMjYtMTItMDRUMTQ6MDY6NTUuMzk1",
        "WiIsIm9mZmxpbmVHcmFjZURheXMiOjcsIm5vdGVzIjoiTmV2ZXIgcHVibGlzaGVkLiBFbWJlZGRlZCBpbiB0",
        "aGUgUnVzdCB0ZXN0cyB0byBwcm92ZSBzaWduZXIgYW5kIHZlcmlmaWVyIGFncmVlLiJ9.pGhefzL4k47CfaEU",
        "1Uc46mHvoGnRZRU4vLMpeEhz8JtzMwQ6sERf-_LTdPGzHhh6e_XFj7NqJ__QaRtujX_HDA",
    );

    #[test]
    fn embedded_key_is_valid() {
        verifying_key().expect("the compiled-in public key must parse");
    }

    #[test]
    fn status_serializes_the_frontend_contract_for_every_verdict() {
        // The outer struct's rename_all does not apply to flattened enum fields.
        // React reads daysLeft; days_left becomes undefined and renders NaN days.
        for (verdict, expected) in [
            (
                Verdict::Licensed { days_left: 13 },
                serde_json::json!({ "state": "licensed", "daysLeft": 13 }),
            ),
            (
                Verdict::Grace { days_left: 3 },
                serde_json::json!({ "state": "grace", "daysLeft": 3 }),
            ),
            (
                Verdict::locked("Licence expired."),
                serde_json::json!({ "state": "locked", "reason": "Licence expired." }),
            ),
        ] {
            let status = LicenseStatus {
                verdict,
                customer: Some("Test fixture".to_owned()),
                license_id: Some("ECO-FIXTURE".to_owned()),
                valid_until: Some("2026-12-04T14:06:55Z".to_owned()),
            };
            let mut expected = expected;
            expected["customer"] = serde_json::json!("Test fixture");
            expected["licenseId"] = serde_json::json!("ECO-FIXTURE");
            expected["validUntil"] = serde_json::json!("2026-12-04T14:06:55Z");
            assert_eq!(serde_json::to_value(status).unwrap(), expected);
        }
    }

    #[test]
    fn real_signed_token_verifies_and_reads() {
        let payload = verify_token(FIXTURE_TOKEN)
            .expect("a token from the real signer must verify against the embedded key");
        assert_eq!(payload.license_id, "ECO-FIXTURE");
        assert_eq!(payload.customer, "Test fixture");
        assert_eq!(payload.product, EXPECTED_PRODUCT);
        assert_eq!(payload.status, "active");
        assert_eq!(payload.v, 1);
        assert_eq!(payload.offline_grace_days, 7);
        assert_eq!(payload.valid_until, "2026-12-04T14:06:55.395Z");
    }

    /// The same matrix `licensing/verify.mjs` runs, against the same real
    /// token, so the oracle and the host cannot drift apart.
    #[test]
    fn real_token_decisions_match_the_oracle() {
        let payload = verify_token(FIXTURE_TOKEN).expect("fixture verifies");
        let clean = Watermark::default();

        // verify.mjs --now 2026-11-21  ->  RUN, 13 days left
        assert_eq!(
            decide(&payload, at("2026-11-21T14:06:55.395Z"), &clean),
            Verdict::Licensed { days_left: 13 }
        );
        // verify.mjs --now 2026-12-08  ->  RUN, inside offline grace
        assert_eq!(
            decide(&payload, at("2026-12-08T14:06:55.395Z"), &clean),
            Verdict::Grace { days_left: 3 }
        );
        // verify.mjs --now 2027-01-01  ->  LOCK, past validUntil plus grace
        assert!(!decide(&payload, at("2027-01-01T00:00:00Z"), &clean).runs());
        // The boundary: one second past validUntil + 7 days still locks.
        assert!(!decide(&payload, at("2026-12-11T14:06:56.395Z"), &clean).runs());
        // And one second before it does not.
        assert!(decide(&payload, at("2026-12-11T14:06:54.395Z"), &clean).runs());
    }

    #[test]
    fn flipping_one_bit_of_a_real_token_breaks_it() {
        let mut bytes = FIXTURE_TOKEN.as_bytes().to_vec();
        // Corrupt a byte inside the payload, leaving the structure intact.
        let target = 20;
        bytes[target] = if bytes[target] == b'A' { b'B' } else { b'A' };
        let mutated = String::from_utf8(bytes).expect("still utf-8");
        assert!(
            verify_token(&mutated).is_err(),
            "a single flipped byte must invalidate the token"
        );
    }

    #[test]
    fn active_inside_window_runs() {
        let verdict = decide(
            &payload("active", "2026-11-20T12:00:00Z", "2026-12-04T12:00:00Z"),
            at("2026-11-21T12:00:00Z"),
            &Watermark::default(),
        );
        assert_eq!(verdict, Verdict::Licensed { days_left: 13 });
        assert!(verdict.runs());
    }

    #[test]
    fn expired_inside_grace_runs_and_warns() {
        let verdict = decide(
            &payload("active", "2026-11-20T12:00:00Z", "2026-12-04T12:00:00Z"),
            at("2026-12-08T12:00:00Z"),
            &Watermark::default(),
        );
        assert_eq!(verdict, Verdict::Grace { days_left: 3 });
        assert!(verdict.runs());
    }

    #[test]
    fn expired_past_grace_locks() {
        let verdict = decide(
            &payload("active", "2026-11-20T12:00:00Z", "2026-12-04T12:00:00Z"),
            at("2027-01-01T12:00:00Z"),
            &Watermark::default(),
        );
        assert!(!verdict.runs());
    }

    #[test]
    fn revoked_locks_before_expiry() {
        let verdict = decide(
            &payload("revoked", "2026-11-20T12:00:00Z", "2026-12-04T12:00:00Z"),
            at("2026-11-21T12:00:00Z"),
            &Watermark::default(),
        );
        assert!(!verdict.runs());
    }

    #[test]
    fn unknown_version_locks() {
        let mut held = payload("active", "2026-11-20T12:00:00Z", "2026-12-04T12:00:00Z");
        held.v = 2;
        assert!(!decide(&held, at("2026-11-21T12:00:00Z"), &Watermark::default()).runs());
    }

    #[test]
    fn other_product_locks() {
        let mut held = payload("active", "2026-11-20T12:00:00Z", "2026-12-04T12:00:00Z");
        held.product = "something-else".to_owned();
        assert!(!decide(&held, at("2026-11-21T12:00:00Z"), &Watermark::default()).runs());
    }

    #[test]
    fn clock_wound_back_behind_last_run_locks() {
        let watermark = Watermark {
            last_seen: Some("2026-11-25T12:00:00Z".to_owned()),
            ..Watermark::default()
        };
        let verdict = decide(
            &payload("active", "2026-11-20T12:00:00Z", "2026-12-04T12:00:00Z"),
            at("2026-11-21T12:00:00Z"),
            &watermark,
        );
        assert!(!verdict.runs(), "a clock behind the last run must not run");
    }

    #[test]
    fn replaying_an_older_token_locks() {
        // The renewal that is already installed.
        let watermark = Watermark {
            issued_at: Some("2026-12-04T12:00:00Z".to_owned()),
            valid_until: Some("2026-12-18T12:00:00Z".to_owned()),
            last_seen: Some("2026-12-04T12:00:00Z".to_owned()),
        };
        // The superseded token someone kept a copy of.
        let verdict = decide(
            &payload("active", "2026-11-20T12:00:00Z", "2026-12-04T12:00:00Z"),
            at("2026-12-05T12:00:00Z"),
            &watermark,
        );
        assert!(
            !verdict.runs(),
            "an older token must not replace a newer one"
        );
    }

    #[test]
    fn forged_signature_is_rejected() {
        // A syntactically perfect token whose signature is zeroes.
        let payload_json = serde_json::to_vec(&serde_json::json!({
            "v": 1,
            "product": EXPECTED_PRODUCT,
            "licenseId": "ECO-0001",
            "customer": "Zein",
            "status": "active",
            "issuedAt": "2026-11-20T12:00:00Z",
            "validUntil": "2099-01-01T00:00:00Z",
            "offlineGraceDays": 7,
        }))
        .expect("payload serializes");
        let engine = base64::engine::general_purpose::URL_SAFE_NO_PAD;
        let token = format!(
            "{}.{}",
            engine.encode(&payload_json),
            engine.encode([0u8; 64])
        );
        let error = verify_token(&token).expect_err("a zero signature must not verify");
        assert!(error.contains("signature"), "unexpected message: {error}");
    }

    #[test]
    fn malformed_tokens_are_rejected() {
        for token in ["", ".", "not-a-token", "a.b.c", "a.", ".b"] {
            assert!(verify_token(token).is_err(), "{token:?} must not verify");
        }
    }

    #[test]
    fn watermark_only_moves_forward() {
        let mut watermark = Watermark {
            issued_at: Some("2026-12-04T12:00:00Z".to_owned()),
            valid_until: Some("2026-12-18T12:00:00Z".to_owned()),
            last_seen: Some("2026-12-05T12:00:00Z".to_owned()),
        };
        // An older payload must leave every field alone, byte for byte: a
        // rejected candidate does not even rewrite the stored formatting.
        advance(
            &mut watermark,
            &payload("active", "2026-11-20T12:00:00Z", "2026-12-04T12:00:00Z"),
            at("2026-12-01T12:00:00Z"),
        );
        assert_eq!(watermark.issued_at.as_deref(), Some("2026-12-04T12:00:00Z"));
        assert_eq!(
            watermark.valid_until.as_deref(),
            Some("2026-12-18T12:00:00Z")
        );
        assert_eq!(watermark.last_seen.as_deref(), Some("2026-12-05T12:00:00Z"));

        // A newer one moves all three.
        advance(
            &mut watermark,
            &payload("active", "2026-12-18T12:00:00Z", "2027-01-01T12:00:00Z"),
            at("2026-12-18T12:00:00Z"),
        );
        assert_eq!(
            watermark.issued_at.as_deref(),
            Some("2026-12-18T12:00:00+00:00")
        );
        assert_eq!(
            watermark.valid_until.as_deref(),
            Some("2027-01-01T12:00:00+00:00")
        );
        assert_eq!(
            watermark.last_seen.as_deref(),
            Some("2026-12-18T12:00:00+00:00")
        );
    }

    /// The case that matters for a client who installs late: a bundled licence
    /// that has already lapsed must still be stored, so the refresh has a
    /// licence id to renew with. Locked, but recoverable without a human.
    #[test]
    fn a_lapsed_bundled_token_is_still_seeded_so_refresh_can_renew() {
        let dir = std::env::temp_dir().join(format!("evs-licence-seed-{}", std::process::id()));
        let file = dir.join("licence.json");
        let _ = fs::remove_dir_all(&dir);

        seed_token(&file, FIXTURE_TOKEN).expect("a verifying token seeds the store");
        let store = load_store(&file);
        assert_eq!(
            store.token.as_deref(),
            Some(FIXTURE_TOKEN),
            "the token must be stored even when it cannot run"
        );
        assert_eq!(
            store.watermark,
            Watermark::default(),
            "seeding must not advance the watermark"
        );

        // The licence id is recoverable, which is what the refresh needs.
        let payload = verify_token(store.token.as_deref().expect("stored")).expect("verifies");
        assert_eq!(payload.license_id, "ECO-FIXTURE");

        // Seeding twice must not replace a token already held.
        seed_token(&file, FIXTURE_TOKEN).expect("second seed is a no-op");

        // And an unsigned token is never stored.
        let _ = fs::remove_dir_all(&dir);
        assert!(seed_token(&file, "not-a-token").is_err());
        assert!(load_store(&file).token.is_none());

        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn missing_store_locks_without_panicking() {
        let status = evaluate(Path::new("does-not-exist-licence.json"));
        assert!(!status.verdict.runs());
        assert!(status.license_id.is_none());
    }
}

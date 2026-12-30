# HTML live preview security

Scope: H4 `add-layout-probe` (live authoring preview and object selection); FR-073,
FR-107, NFR-07–10; [Decision 0064](decisions/0064-html-layout-evidence-and-selected-element-chat.md).
Companion to [HTML layout checks and bounded repairs](html-layout-checks.md).

The live preview is the only place where generated HTML runs inside the desktop
webview. The MP4 render path is unchanged: it still runs in the isolated headless
Chromium worker (see [architecture](architecture.md#h2-manual-html-render-boundary)).
This page records the preview's isolation controls, the evidence behind them and
the risks that remain. It reflects the H4 task 3.2 audit, corrected by the native
WebView2 run of 2026-12-29 (task 5.2).

## Trust model

| Party | Trust | Authority |
|---|---|---|
| Rust host (`html_preview.rs`, `project_manager/html_layout.rs`) | Trusted | Owns the active project, preview capabilities, served bytes and selection revalidation |
| Editor (`main` webview, `HtmlLayoutPreview.tsx`) | Trusted | Opens or closes a preview by scene ID and forwards a selection to the host |
| Adapter (`html_preview_adapter.js`, injected by the host) | Trusted code in an untrusted frame | Controls playback, draws overlays in the frame and reports clicks |
| Scene HTML/JS | Untrusted | Runs only in an opaque sandboxed child frame |

Every message from the frame is treated as untrusted. The host revalidates the
selection when the editor submits it and again when the follow-up task freezes it.

## Preview protocol

- Custom scheme `evs-preview` (`evs-preview://localhost/<capability>/<path>`). On Windows
  it is `http://evs-preview.localhost/...`. Requests are parsed only in the exact issued
  form: no `%`, `\`, `?`, `#` or `@`, at most 1,024 bytes, a valid capability and a
  relative resource path (`html_layout.rs` `parse_request_url`).
- `open_html_layout_preview` issues one 64-hex capability for one saved scene. It
  serves only that scene's accepted source, approved resources, the frozen style and the
  pinned runtime. Limits: 1 MiB source, 32 MiB per asset, 160 MiB per session,
  2,048 requests and a 900-second TTL (`html_layout.rs:10-18`). A request flood
  revokes the capability.
- The scene document is served once. A reload revokes the preview. Replacing the
  preview, changing the project, saving or replacing the source, closing the window or
  expiry revokes it too. A revoked capability cannot attach a selection.
- Only the `main` webview may reach the protocol (`html_preview.rs:282`). The preview
  commands call `require_main`, which checks the webview label, window label and
  editor URL (`html_preview.rs:139`).
- Response headers: per-capability CSP, `X-Content-Type-Options: nosniff`,
  `Cache-Control: no-store`, `Referrer-Policy: no-referrer`,
  `X-DNS-Prefetch-Control: off` and a deny-all `Permissions-Policy`
  (`html_preview.rs:254-275`). Wrong destinations, methods, hosts, ports and userinfo
  return 403 or 405.

Opening the preview or closing it never changes the accepted scene source.

## Child-frame CSP and sandbox

`content_policy` (`html_layout.rs:548`) gives each capability this policy:

```text
default-src 'none'; script-src <scope> 'unsafe-inline'; style-src <scope> 'unsafe-inline';
img-src <scope> data:; font-src <scope> data:; connect-src 'none'; media-src 'none';
frame-src 'none'; child-src 'none'; worker-src 'none'; object-src 'none';
manifest-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors <editor origins>;
sandbox allow-scripts
```

`<scope>` is `evs-preview://localhost/<capability>/`. The editor renders the frame
as `<iframe sandbox="allow-scripts" referrerPolicy="no-referrer">` with no `allow`
attribute (`HtmlLayoutPreview.tsx:417`). Without `allow-same-origin` the frame has
an opaque (`null`) origin. It has no top navigation, popups, forms or persistent storage.

Before scene code runs, the adapter makes these globals throw on access:
`localStorage`, `sessionStorage`, `indexedDB`, `caches`, `cookieStore`, `document.cookie`,
`__TAURI__`, `__TAURI_INTERNALS__`, `__TAURI_IPC__`, `ipc` and `webkit`. It makes
`window.open` return `null` and leaves `Worker`, `SharedWorker` and
`RTCPeerConnection` undefined (`html_preview_adapter.js`). These defenses add to
the CSP and the sandbox and do not replace them. On Windows the
`__TAURI_INTERNALS__` override fails, as the next section explains.

## Tauri IPC and capability scoping

The frame gets no native authority. These layers enforce it:

1. The child CSP has `connect-src 'none'` and no `ipc:` source, so Tauri's fetch IPC
   request never leaves the frame.
2. Tauri's fetch IPC reads the `Origin` header. The opaque frame sends `null`, which
   is rejected.
3. On Windows a message sent with `window.chrome.webview.postMessage` from a child frame
   goes only to a handler registered for that frame. wry 0.55.1 registers a handler for the
   main frame only (`add_WebMessageReceived`), so the message is dropped.
4. The preview commands and the protocol handler accept only the `main` editor.

**The invoke key is not one of these layers on Windows.** Tauri 2.11.5 asks for its
start-up scripts in the main frame only (`for_main_frame_only: true`), but WebView2 always
adds them to child frames too, as wry documents. They run before the adapter and lock
`__TAURI_INTERNALS__`, so the adapter cannot hide it and scene code can read the invoke
key. The native run sent `create_scene` with the real key from inside the frame, by fetch
and by both message forms. No call reached the host, and the identical message sent from
the editor did create a scene.

The main webview's policy stays scoped. The main CSP adds only
`frame-src evs-preview://localhost http://evs-preview.localhost`. It has no
`script-src`, so scripts fall back to `default-src 'self'`, and `connect-src` allows
IPC only. `withGlobalTauri` is off, there is one `main` window and the asset scope is
`[]`. `capabilities/default.json` is the only capability file: it is local, applies to
`windows: ["main"]` and grants exactly `core:default`, `dialog:allow-open`,
`updater:default` and `process:allow-restart`. H4 added only `"local": true`. The test
`h4_audit_main_webview_policy_and_capabilities_stay_scoped` pins this whole configuration.

## Exercise preview (H5)

An exercise preview uses the same protocol, capability rules, headers and opaque frame. The differences are:

- **Application-written page.** The application writes the page from approved question data. The questions are inert JSON; the
  model and the teacher never supply markup or script. The frame is still treated as untrusted: a project folder received from
  someone else could hold a page with matching but altered records. It would run with the same isolation as scene code.
- **A tighter script policy.** `'unsafe-inline'` is replaced by the SHA-256 of the page's one fixed start line. The page also
  carries its own policy, which stays active in the exported folder.
- **No messages.** The editor sends nothing to the frame and does not listen to it.
- **Exact bytes.** The host serves the accepted package after checking every hash against its approval. It adds one script,
  `exercise_preview_guard.js`, which removes storage, IPC, `window.open` and worker names before other scripts run. The guard is
  defence in depth and is not part of the export.
- **Reset is a new session.** Each address is served once, so Start again opens a new capability. Only one exercise
  preview is open at a time, and it ends when the accepted package changes.

## Message validation

Editor side (`HtmlLayoutPreview.tsx:308`): the editor accepts a message only when
`event.source` is the current iframe window and `event.origin === "null"`. The preview
lease must be live, the capability must be the current one and the message must have
exactly the expected keys. The editor then checks the selection against the scene,
source hash, registry and time. It forwards the selection to the host, which validates
it (`validate_html_layout_selection`). The host checks it again when it freezes the
follow-up task. A selection never writes to the scene directly.

Frame side (`html_preview_adapter.js:166`): the adapter acts on a control message only
after boot and before expiry. The message must come from `window.parent`, its origin
must be in the host-issued `parentOrigins` and its capability must match. It must also
have exactly the expected keys and a valid time and object. Clicks count only when
`event.isTrusted` is set (`:223`), so a synthetic click cannot create a selection.

The Python agent rechecks a frozen selection against the exact source supplied for
composition (`html_composition.py` `verify_html_selection`). The composer refuses a
Manim task that carries a selection, layout evidence or a preview capability, with
`ENGINE_MISMATCH`. Rust refuses a selection for a non-HTML scene.

## Navigation guard

The `html-preview-isolation` plugin's `on_navigation` hook calls `navigation_allowed`
(`html_preview.rs:313`):

- Windows reports only top-level navigations to this hook, so it never allows a
  top-level navigation to a preview URL. The editor can never become a preview document.
- On macOS and Linux the hook allows a preview URL only for the one not-yet-served
  `scene.html` of a live capability.
- Editor URLs and `about:blank` are always allowed. While any preview is live,
  navigation to anything else is refused.
- If the project lock is busy, the hook does not wait for it. In that case it refuses
  every navigation except to editor URLs and `about:blank`.

When the editor sees the frame's `onLoad` fire more than once, it releases the preview.

## Overlays and export

The adapter draws areas, findings and selection highlights inside the child frame
(`data-evs-editor-overlay`). Render and export never serve the adapter. The capture
page in `html_worker` receives only the pinned runtime, the validated scene, approved
resources and the frozen style. So the MP4 cannot contain editor overlays and the
flattened player does not offer DOM selection
(`renderer/tests/test_html_export_overlays.py`).

## Evidence

### Native WebView2 run (task 5.2, 2026-12-29)

Real app window, WebView2 159, a debug build with the `desktop-e2e` feature, driven with
real mouse input through the DevTools protocol. That build sets `withGlobalTauri` and adds
test plugins, so it exposes more than a release build.

| Attempt from inside the scene frame | Result |
|---|---|
| `__TAURI__`, storage, IndexedDB, caches, cookies | Refused |
| Parent DOM, top navigation, `window.open` | Refused |
| Fetch to `ipc.localhost`, another host or another resource; external image or script | Refused |
| `eval` | Refused by the CSP |
| `create_scene` with the real invoke key, by fetch, string message and object message | Did not reach the host; the same message from the editor did |
| Forged selection: wrong capability, unknown object, extra field, stale source | Ignored or rejected |
| Synthetic click | No selection |
| Frame reload | Preview closed |

### Automated tests

Recorded by the task 3.2 audit on Windows. Unit and jsdom level only.

| Threat | Tests |
|---|---|
| Forged or misaddressed messages to the editor | `src/security/htmlPreviewMessages.security.test.tsx`; `HtmlLayoutPreview.test.tsx`; Rust `h4_selection_rejects_malformed_mismatched_and_unknown_inputs` |
| Forged control messages into the frame | `src/security/htmlPreviewAdapter.security.test.ts` (19 forged variants ignored, expiry, untrusted click, no boot) |
| Frame reaching Tauri IPC or native commands | `h4_audit_child_policy_denies_network_frames_workers_and_native_authority`, `h4_audit_only_the_editor_origin_may_issue_preview_commands`, adapter test "withholds Tauri IPC" |
| External network resources | `h4_audit_child_policy_…`, `h4_audit_preview_refuses_wrong_destinations_origins_and_request_floods`, `h4_audit_preview_responses_are_locked_down`, `h4_preview_serves_only_approved_resources_and_preserves_source` |
| Frame or editor navigation | `h4_audit_navigation_never_makes_the_editor_a_preview_or_leaves_the_editor`, `h4_preview_document_cannot_be_reloaded_or_opened_as_top_level` |
| Main webview policy widening | `h4_audit_main_webview_policy_and_capabilities_stay_scoped` |

Audit results: `cargo fmt --check` and `cargo clippy --all-targets --all-features -- -D warnings`
passed. `cargo test` passed 228 lib tests, with 0 failures. The audit's Vitest run passed
34 of 34 tests in 3 files. Current pass counts for the whole tree are recorded in the
[implementation ledger](implementation-ledger.md).

## Residual risks

- **On Windows isolation depends on the CSP and on wry's missing frame handler.** Scene code
  can read the invoke key, Tauri treats the `evs-preview` protocol as a local URL and the
  app has no app ACL manifest. Any context that holds the key and can reach the host could
  therefore call app commands. A `connect-src` that allows IPC, a frame-level message
  handler in a later wry or Tauri release, or a `remote` capability would break isolation.
  The scoped-config test catches only the configuration changes. Repeat the native
  invoke-key check after every Tauri or wry upgrade.
- **On macOS and Linux the navigation hook cannot tell a top-level load from a frame
  load.** It therefore allows the unserved `scene.html`. The server then relies on
  `Sec-Fetch-Dest: iframe` when the header is present and skips that check when it is
  absent. The frame lacks `allow-top-navigation`, so only the trusted editor could
  trigger a top-level navigation, and that gives no escalation. Whether WKWebView sends
  `Sec-Fetch-Dest` for custom schemes has not been verified.
- **Preview resources other than the document send `Access-Control-Allow-Origin: *`.**
  The opaque frame needs this to load fonts. Exposure is bounded by the unguessable
  capability and by `connect-src` in both webviews.
- **Only WebView2 on Windows has been verified.** WKWebView on macOS and a release build
  have not been run.

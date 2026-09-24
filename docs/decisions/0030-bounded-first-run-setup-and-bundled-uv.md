# 0030: Bounded first-run probing, a component stepper, and bundled `uv`

Date: 2026-09-24

Status: Implemented locally; automated suites pass. Native first-run acceptance on a clean Windows machine is pending.

Affected requirements: FR-050–052 and FR-098 (dependency status and rendering readiness); PRD sections 17.3–17.4 (supported environment and dependency bundling); NFR-05–06 (bounded command surface). Decision 0028 remains in force for the release channel; this record amends the first-run provisioning it left open.

## Context

The 1.0.2 installer produced an application that froze on first launch. The window reported "Not Responding" behind a modal Windows dialog: `python.exe — The application was unable to start correctly (0xc0000142)`. "Check again" appeared to do nothing, and the three named components carried no installed-or-missing marks.

Four separate defects produced that single symptom.

1. **Probing blocked the UI thread with no time bound.** `get_python_runtime_status` was a synchronous `#[tauri::command]`, so Tauri ran it on the main thread. It probed up to four interpreter candidates with `Command::output()`, which has no timeout. A child that never exits blocks its caller forever, and the window with it.

2. **Nothing suppressed Windows hard-error dialogs.** No spawn in the crate set an error mode or a creation flag. `0xc0000142` is `STATUS_DLL_INIT_FAILED`; Windows answers it with a modal dialog that no one can dismiss, because the process that would own it is itself frozen. So defect 2 supplied the child that never exits, and defect 1 turned that into a frozen application.

3. **The stripped environment caused the DLL failure in the first place.** `base_command()` cleared the environment and rebuilt a fifteen-entry allowlist with `PATH` overwritten to `system32;Windows;Wbem`. That is correct for `uv`, which this application controls. It is wrong for a *system* CPython, whose runtime DLLs commonly sit outside its own directory: denied the user's `PATH`, it fails DLL initialisation instead of reporting a version.

4. **There was no per-component state to display.** `RuntimeStatus` carried one `ready` flag, one prose `message` and a flat `missing_modules` list. The setup screen's component list was a hardcoded `const` array with nothing bound to it, which is why no marks ever appeared, and the list was hidden outright while installing.

A fifth defect was found while fixing these, and threatens the ability to test any of it. `workspace_python()` resolved `env!("CARGO_MANIFEST_DIR")/../../../.venv` — a path baked in at compile time — and was not gated to debug builds. A *release* installer built on a developer's own machine would therefore adopt that machine's `.venv`, work perfectly there, and fail on every clean machine. Local installer testing could not have caught a first-run bug while that held.

## Decision

- **Every child this module spawns is bounded and quiet.** Probes run under an 8-second deadline and are killed past it; a timed-out probe is simply "not usable". `SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX | SEM_NOOPENFILEERRORBOX)` is set once at startup, before anything can spawn, and children inherit it because `CREATE_DEFAULT_ERROR_MODE` is never passed. Spawns carry `CREATE_NO_WINDOW`. A broken interpreter now yields a failure exit code instead of a modal dialog.

- **The status command is `async` and probes on a blocking worker.** Even with deadlines, interpreter probing does not belong on the thread that draws the window.

- **A system interpreter — and only a system interpreter — receives the user's real `PATH`.** This addresses the root cause rather than hiding its symptom. `PATH` carries directories, not credentials, so the secret boundary is unchanged: every other variable is still dropped, and a test asserts no secret-bearing variable reaches a system probe. The managed and `uv` paths keep the strict environment.

- **`RuntimeStatus` carries one typed row per setup step.** Required rows — Python 3.11, Manim CE 0.20.1, renderer packages, FFmpeg — gate the studio. Optional rows — LaTeX, the AI assistant CLI, `manim-physics` — are reported and never block. Each row carries its own state, found and required versions, and path. A version mismatch reads as `Unsupported` ("0.18.1 found, 0.20.1 required"), which the old flat `missing_modules` list could not express at all. Versions are compared on their numeric release components only, so a pre-release or local build of the pinned version — `0.20.1rc1`, `0.20.1.dev0` — is accepted; a developer must not be locked out of their own pinned checkout by a suffix.

  The optional rows are a first-run orientation only. Once the agent is running, `dependency_check.py` remains the authority, and the wizard says so rather than implying the two are the same check.

- **The stepper stays visible throughout**, including during the install, with the live stage marking its own rows `Installing`. A satisfied row is never downgraded. "Check again" shows that it is running and stamps the time it last completed.

- **A failed status call holds the studio back.** It previously left `status` null and fell through to the application shell with no runtime behind it.

- **`uv` ships as a bundled Tauri resource.** The pinned download survives only as a fallback for a build whose resources lack it. This removes a GitHub round-trip from the first run — the step most likely to be blocked on a restricted network — while the version and SHA-256 stay pinned in `python_runtime.rs` as the single source of truth, which `scripts/fetch-uv.ps1` reads rather than repeats.

- **`workspace_python()` is compiled out of release builds.** A shipped binary must never consult a build-machine path.

- **Provisioning writes a per-attempt log** under the runtime's `logs/`, surfaced by an "Open log" action, so a failed install leaves evidence rather than a truncated stderr tail. A **Repair** action clears the provisioned environment and reruns, because the runtime survives an application reinstall and would otherwise mask a broken first run.

- **The wizard stays in the application; it is not an NSIS installer page.** Provisioning downloads roughly 400 MB. Inside an installer that would demand elevation, offer no clean cancel or resume, and be redone by every passive updater run. In the application it is cancellable, resumable, needs no administrator rights, and can be reopened to repair an existing install.

## Consequences

- The first run can no longer hang. `capture_with_deadline` has a regression test that spawns a child which never exits and asserts it is killed inside the deadline.
- The installer grows by roughly 20 MB for the bundled `uv`, in exchange for one fewer network dependency on first run.
- A locally built installer now behaves like a clean machine, which is what makes `pnpm package:local` a trustworthy iteration loop rather than a false positive. `RELEASING.md` records that loop.
- `uv/uv.exe` is gitignored and fetched by script, so a clean checkout has no binary in it and the release workflow fetches one before building. The committed `uv/README.md` keeps the directory — and therefore the Tauri resource mapping — resolvable.
- The architecture boundary is unchanged in kind: two bounded commands are added (`repair_python_runtime`, `reveal_runtime_log`), both taking no caller-supplied paths. The frontend still passes IDs only, and Rust still owns every path.
- Manim version mismatch is now a *blocking* required-row state rather than silently accepted. A user with Manim 0.18.x who previously reached the studio and failed at render time is now told why at setup.

# 0054: A native Intel macOS build, unsigned, beside the Windows build

Date: 2026-11-23

Status: **Implemented; automatically verified on Windows; macOS compile, test and native acceptance pending** (the `checks-macos` CI job, and A0 gate 5 on the client's MacBook). The Windows build is unchanged and stays the other supported target.

Requirements: section 16 (export invokes `ffmpeg` and `ffprobe`), section 17.3 (supported environment), section 17.4 (future packaging), ENG-01 (runtime root), ENG-02 (FFmpeg reachable as `ffmpeg`; ffprobe a prerequisite), ENG-03 (the device probe on Metal), ENG-06 (bounded, accurately explained failures), ENG-07, ENG-08, ENG-10, ENG-11 (filtered child environments, no host paths). Related: Decision 0036 (open; blocks distribution), Decision 0038 (the unmeasured client device), Decision 0053 (ManimGX required), `OPENSPEC_MANIMGX.md` §4, §10, §11.

## Why

The client runs the Windows `.exe` inside a virtualized Windows guest on a Mac. ManimGX renders through Direct3D 12 on Windows and ships no Windows CPU renderer, and the hypervisor exposed no usable Direct3D 12 device to the guest, so the install-time device probe of ENG-03 failed there. Decision 0038 anticipated exactly this: "if the guest turns out to have no usable Direct3D 12 device, the remedy was always going to be the macOS build of §4". That build is this decision.

The client's machine answers `OPENSPEC_MANIMGX.md` §11 question 1: a 13-inch 2019 MacBook Pro, Intel Core i7 (x86_64), Intel Iris Plus Graphics 655, 16 GB, macOS Sequoia 15.7.7. ManimGX 0.1.1 publishes `manimgx-0.1.1-cp313-abi3-macosx_11_0_x86_64.whl`, and on macOS it draws through Metal. Question 2 — whether to add a macOS target — is answered yes.

## Scope

- **Intel only.** `x86_64-apple-darwin`, matching the client's machine. Apple Silicon and universal binaries are deferred: the client does not need them, and they double the macOS test surface.
- **Unsigned and not notarized.** `apps/desktop/src-tauri/tauri.macos.conf.json` sets `signingIdentity: null` and `minimumSystemVersion: "11.0"`, the floor of the `macosx_11_0` ManimGX wheel. Gatekeeper blocks the first launch until System Settings → Privacy & Security → Open Anyway. Developer ID signing and notarization slot in later at that same file: a `signingIdentity`, plus the `APPLE_CERTIFICATE`, `APPLE_CERTIFICATE_PASSWORD`, `APPLE_ID`, `APPLE_PASSWORD` and `APPLE_TEAM_ID` secrets the Tauri bundler reads in CI.
- **No engine change.** The pinned ManimGX package set, `ty` 0.0.89, the device probe, the selection record and the explicit Manim CE fallback of Decision 0053 are identical on both platforms. Every pinned distribution was checked on PyPI for a CPython 3.13 Intel-macOS wheel (or a pure-Python one) before this was started, including `ty` (`macosx_10_12_x86_64`), `numpy`, `pillow`, `skia-pathops` (`universal2`) and `imageio-ffmpeg`.

This supersedes the consequence in Decision 0038 that "the remedy is the macOS build" as a likely direction: it is now a built target. Decision 0038's assumption that ManimGX renders on the client's device stays unmeasured until the probe runs on the MacBook.

## What the macOS build needed

**`uv` on macOS.** The pins in `python_runtime.rs` were Windows-only. The Windows literals stay first under their original names, because `scripts/fetch-uv.ps1` reads the first `const NAME: &str = "..."` match. The Intel macOS pins live under their own names (`UV_ARCHIVE_MACOS_X64`, `UV_SHA256_MACOS_X64`, `UV_MEMBER_MACOS_X64`) and were taken from the 0.12.10 release page, not derived. The app carries only a zip reader, and the macOS release is a tarball, so rather than add `flate2` and `tar` for a fallback the bundle should never need, a macOS bundle without `Resources/uv/uv` fails setup with "The application bundle is missing its package installer; reinstall the app." `scripts/fetch-uv.sh` places and verifies the binary before every macOS build. `uv python install` keeps `--no-bin` everywhere and passes `--no-registry` only on Windows, the only platform with a registry for uv to write.

**The runtime root is `$HOME/.mx/runtime` on macOS,** the same short root as Windows. macOS has no MAX_PATH to clear, but the app-data directory, `~/Library/Application Support/<identifier>`, contains a space every hosted tool would have to quote correctly forever, and one location on both platforms is one location to document, reset and redact. The legacy app-data root is still read, never migrated.

**No bare system Python on macOS.** `/usr/bin/python3` is a stub that, without the Command Line Developer Tools, opens Apple's "install the developer tools" dialog instead of answering a probe — a modal prompt raised by a status check. No macOS release ships Python 3.13, so it could only ever be reported unsupported. `EVS_PYTHON_BIN`, the managed, legacy and workspace candidates are unchanged.

**`PATH` for a Finder launch.** An app started from Finder inherits launchd's `/usr/bin:/bin:/usr/sbin:/sbin`, which holds no Homebrew, MacTeX or npm globals, so `codex`, `claude`, `ffprobe` and LaTeX were all invisible to a Finder launch and visible to a terminal launch of the same binary. `run()` now appends, when they exist and are not already present, exactly: `/usr/local/bin`, `/opt/homebrew/bin`, `/Library/TeX/texbin`, `$HOME/.local/bin`, `$HOME/.npm-global/bin`, `/usr/local/sbin`. It deliberately does not run the user's login shell (`zsh -ilc`): that would execute arbitrary dotfiles at every launch and make the result depend on them. `PATH` carries directories, not credentials, and every existing child allowlist already passes it through, so the environment-filter boundary is not widened.

**FFmpeg reachable as `ffmpeg`.** This was a latent bug on both platforms that the macOS build exposed. `imageio-ffmpeg` names its binary `ffmpeg-macos-x86_64-v7.1` or `ffmpeg-win-x86_64-v7.1.exe`, never `ffmpeg`, so prepending its folder to `PATH` made nothing resolvable by the bare `"ffmpeg"` that export, the soundtrack mux, the sequence stitch and the preview thumbnail invoked. Windows exports worked only where a package manager had also put a real `ffmpeg` on `PATH`. The host now gives the wheel's binary a stable name inside the owned runtime root — `<runtime>/bin/ffmpeg` as a symlink on unix, `<runtime>\bin\ffmpeg.exe` as a copy on Windows, where a symlink needs Developer Mode — after verification and again on each resolve, replacing a stale entry and refusing to write anywhere that resolves outside the root. `ResolvedRuntime.ffmpeg_dir` is that `bin` folder, and the agent is handed the executable as `EVS_FFMPEG`, a host-resolved file and never a frontend value. The new `renderer_agent/tools.py` puts the host's executable, else `PATH`'s, else the bare name, into argv at every call site, so the name and the child `PATH` no longer matter.

**FFprobe is a prerequisite, not provisioned.** The wheel ships no `ffprobe`, which export uses to measure the container duration and validate the result. It is found on `PATH` (Homebrew's, after the augmentation above) and reported as its own dependency row — `ffprobe` was added to the `dependency-report.schema.json` name enum — with macOS guidance `brew install ffmpeg`. It is not required *for rendering*, because a preview renders without it, so its absence does not close readiness; an export without it stops before any encoding with a sanitized `MISSING_DEPENDENCY` message instead of silently dropping a trailing hold and then failing validation with an OS error. Provisioning `ffprobe` is deferred.

**Platform wording.** The device-failure messages name Metal on macOS ("ManimGX renders through Metal and has no CPU renderer on macOS. Updating macOS, or running on hardware with a working Metal device, is the fix.") and keep the Windows Direct3D 12 and graphics-driver text unchanged; both statements are true of 0.1.1, whose CPU renderer ships only in the Linux wheels. A failed reveal says "Finder" on macOS. The frontend detects the platform read-only, from the user agent, for wording and for Cmd-based shortcuts; it sends no platform value to Rust.

**Allowlists.** The host's provisioning and probe children inherit `TMPDIR`, `USER`, `LOGNAME` and `LANG` as well; macOS gives each user a private `TMPDIR` and sets no `TEMP`. The Codex and Claude Code children gain `TMPDIR`, `USER`, `LOGNAME` and `SHELL`. `FORBIDDEN_ENV_PARTS` filtering and the secret-exclusion tests are unchanged. The render child's `PASSTHROUGH_ENVIRONMENT` already carried `TMPDIR` and `PATH` and needed nothing.

**Release.** The release matrix gains `macos-15-intel`, and the updater manifest moved out of the matrix into one `publish` job that writes a single `latest.json` with both `windows-x86_64` and `darwin-x86_64` entries, signed by the same key, failing if either signature is missing. Written per matrix job, the platforms would overwrite each other, and an installed Windows client reading a manifest without its entry gets an updater error.

## Licensing

**Decision 0036 is still open and still blocks distribution.** A macOS build is a second distribution channel for the same GPL-3.0-or-later ManimGX wheel, which 0036 already names. This decision builds and tests it; it publishes nothing, tags nothing, and does not touch 0036's question.

## Not done

Apple Silicon or universal builds; Developer ID signing and notarization; a provisioned `ffprobe`; process-group kills in `kill_tree` and the static gate's child handling; any release. Claude Code keeps its macOS credentials in the login Keychain, which the filtered environment does not obviously reach — unmeasured, and to be reported from the client acceptance run rather than worked around.

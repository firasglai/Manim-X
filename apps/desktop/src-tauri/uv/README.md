# Bundled `uv`

The pinned `uv` binary for the platform being built is downloaded here and
bundled as a Tauri resource, so a first run provisions Python without a GitHub
round-trip:

- `uv.exe` (Windows x64) by `scripts/fetch-uv.ps1` (`pnpm fetch:uv`)
- `uv` (Intel macOS, `x86_64-apple-darwin`) by `scripts/fetch-uv.sh`
  (`pnpm fetch:uv:mac`), which also marks it executable

Neither binary is committed — both are gitignored, and this file exists only so
the directory survives a clean checkout and the Tauri resource mapping always
resolves.

The version and SHA-256s are pinned in `../src/python_runtime.rs` (`UV_VERSION`,
`UV_SHA256` for Windows, `UV_SHA256_MACOS_X64` for macOS), which is the single
source of truth; the fetch scripts read them from there rather than repeating
them.

If `uv.exe` is missing from a Windows install, the app falls back to the pinned
download. A macOS bundle has no such fallback — the app carries no unpacker for
the release tarball — so setup stops with "reinstall the app" instead, and the
macOS build scripts always fetch `uv` first.

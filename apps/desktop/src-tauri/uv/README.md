# Bundled `uv`

`uv.exe` is downloaded here by `scripts/fetch-uv.ps1` and bundled as a Tauri
resource, so a first run provisions Python without a GitHub round-trip.

The binary itself is **not** committed — it is gitignored, and this file exists
only so the directory survives a clean checkout and the Tauri resource mapping
always resolves.

The version and SHA-256 are pinned in `../src/python_runtime.rs` (`UV_VERSION`,
`UV_SHA256`), which is the single source of truth; the fetch script reads them
from there rather than repeating them. If the binary is missing at install time
the app falls back to the pinned download, so a build without it still works.

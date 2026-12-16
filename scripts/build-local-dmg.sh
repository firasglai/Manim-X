#!/usr/bin/env bash
# Builds an Intel macOS .dmg locally, unsigned and without updater artifacts.
#
# The macOS counterpart of scripts/build-local-installer.ps1. The release build
# signs its bundle for the updater, which needs TAURI_SIGNING_PRIVATE_KEY, and
# that key lives only in CI, so a plain `tauri build` fails on a developer Mac.
# This script turns updater artifacts off for the local run and builds the
# `.app` and `.dmg` for x86_64-apple-darwin only. The result is otherwise the
# real thing: the same bundled resources, the same release profile, and the
# same runtime resolution a clean machine sees.
#
# Unsigned and not notarized (Decision 0054): Gatekeeper blocks the first
# launch until "Open Anyway" in System Settings -> Privacy & Security.
# Decision 0036 still blocks distributing any build that provisions ManimGX,
# so this is for local and client-acceptance testing only.
#
# Usage: bash scripts/build-local-dmg.sh [--skip-frontend] [--skip-uv]
set -euo pipefail

skip_frontend=0
skip_uv=0
for argument in "$@"; do
  case "$argument" in
    --skip-frontend) skip_frontend=1 ;;
    --skip-uv) skip_uv=1 ;;
    -h|--help)
      sed -n '2,17p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      echo "Unknown argument: $argument" >&2
      exit 2
      ;;
  esac
done

if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "This script builds the macOS bundle and must run on macOS." >&2
  exit 1
fi

target="x86_64-apple-darwin"
repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
output_dir="$repo_root/dist-local"
cd "$repo_root"

if [[ "$skip_uv" -eq 0 ]]; then
  echo "==> Ensuring the bundled uv is present"
  bash "$repo_root/scripts/fetch-uv.sh"
else
  # Unlike Windows there is no pinned-download fallback on macOS: a bundle
  # without uv/uv cannot provision its runtime.
  echo "warning: --skip-uv given; the bundle needs apps/desktop/src-tauri/uv/uv to set itself up." >&2
fi

if ! rustup target list --installed 2>/dev/null | grep -qx "$target"; then
  echo "==> Adding the Rust target $target"
  rustup target add "$target"
fi

# Say out loud whose licence is about to be compiled in.
bundled_licence="$repo_root/licensing/bundle/licence.json"
if [[ -f "$bundled_licence" ]]; then
  summary="$(node -p "const p = require(process.argv[1]).payload; [p.licenseId, p.customer, 'valid to ' + p.validUntil].join(' - ')" "$bundled_licence")"
  echo "==> Bundled licence: $summary"
else
  echo "==> No bundled licence. The installed app will ask for one on first run."
fi

# The signing key is CI-only. Clearing it makes the intent explicit.
export TAURI_SIGNING_PRIVATE_KEY=""
export TAURI_SIGNING_PRIVATE_KEY_PASSWORD=""

if [[ "$skip_frontend" -eq 0 ]]; then
  echo "==> Building the frontend"
  pnpm build
fi

echo "==> Building the .app and .dmg for $target (unsigned, no updater artifacts)"
config_patch="$(mktemp "${TMPDIR:-/tmp}/evs-local-build.XXXXXX")"
trap 'rm -f "$config_patch"' EXIT
printf '%s' '{"bundle":{"createUpdaterArtifacts":false}}' > "$config_patch"
pnpm --filter "@educational-video-studio/desktop" tauri build \
  --target "$target" --bundles app,dmg --config "$config_patch"

bundle_root="$repo_root/apps/desktop/src-tauri/target/$target/release/bundle"
dmg="$(ls -t "$bundle_root/dmg/"*.dmg 2>/dev/null | head -n 1 || true)"
if [[ -z "$dmg" ]]; then
  echo "No .dmg was produced under $bundle_root/dmg." >&2
  exit 1
fi

# The bundled uv must keep its exec bit, or first-run setup cannot start it.
app="$(ls -dt "$bundle_root/macos/"*.app 2>/dev/null | head -n 1 || true)"
if [[ -n "$app" ]]; then
  bundled_uv="$app/Contents/Resources/uv/uv"
  if [[ -x "$bundled_uv" ]]; then
    echo "==> Bundled uv is executable: $(ls -l "$bundled_uv")"
  else
    echo "The bundle's Contents/Resources/uv/uv is missing or not executable." >&2
    exit 1
  fi
fi

mkdir -p "$output_dir"
destination="$output_dir/Educational-Video-Studio-local-x64.dmg"
cp -f "$dmg" "$destination"
size_mb="$(du -m "$destination" | awk '{print $1}')"
echo
echo "Disk image ready: $destination (${size_mb} MB)"
echo

# Read the identifier from the config rather than repeating it: it names the
# app data directory that holds the stored licence.
identifier="$(node -p "require(process.argv[1]).identifier" "$repo_root/apps/desktop/src-tauri/tauri.conf.json")"
echo "To test a genuine first run, clear the provisioned runtime first: it"
echo "survives an app reinstall and would otherwise mask a broken setup:"
echo "  rm -rf ~/.mx/runtime"
echo "Or use the wizard's own Repair action, which clears it in place."
echo
echo "To test the licence gate from scratch, also clear the stored licence."
echo "The installed build re-seeds it from the bundled one on next launch:"
echo "  rm -f ~/Library/Application\\ Support/$identifier/licence.json"
echo
echo "Launch it from Finder, not a terminal, to exercise the PATH a client gets."

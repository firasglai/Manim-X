#!/usr/bin/env bash
# Downloads the pinned Intel macOS `uv` binary into the Tauri resource directory.
#
# The macOS counterpart of scripts/fetch-uv.ps1. The app provisions its Python
# runtime with `uv`, and on macOS it carries no unpacker for the release
# tarball, so a bundle built without `uv/uv` cannot set itself up: this script
# runs before every macOS build.
#
# The version, archive name, member name and SHA-256 are NOT repeated here.
# They are read from apps/desktop/src-tauri/src/python_runtime.rs, which stays
# the single source of truth (UV_VERSION and the *_MACOS_X64 pins), so a pin
# changed in Rust cannot silently disagree with the binary this script places.
#
# Safe to re-run. An existing binary that still runs is kept unless --force is
# given. An archive that fails its pinned checksum is discarded, never unpacked.
#
# Usage: bash scripts/fetch-uv.sh [--force]
set -euo pipefail

force=0
for argument in "$@"; do
  case "$argument" in
    --force) force=1 ;;
    -h|--help)
      sed -n '2,16p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      echo "Unknown argument: $argument (expected --force)" >&2
      exit 2
      ;;
  esac
done

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
runtime_source="$repo_root/apps/desktop/src-tauri/src/python_runtime.rs"
destination_dir="$repo_root/apps/desktop/src-tauri/uv"

if [[ ! -f "$runtime_source" ]]; then
  echo "Could not find $runtime_source. Run this from a full checkout." >&2
  exit 1
fi

# rustfmt may wrap a long literal onto the next line, so the source is read as
# one line before matching `const NAME: &str = "value";`.
flattened="$(tr '\r\n' '  ' < "$runtime_source")"
read_pin() {
  local name="$1" value
  value="$(printf '%s' "$flattened" \
    | grep -oE "const[[:space:]]+${name}[[:space:]]*:[[:space:]]*&str[[:space:]]*=[[:space:]]*\"[^\"]+\"" \
    | head -n 1 \
    | sed -E 's/.*"([^"]+)"$/\1/')" || true
  if [[ -z "$value" ]]; then
    echo "Could not read $name from python_runtime.rs. Has the constant been renamed?" >&2
    exit 1
  fi
  printf '%s' "$value"
}

version="$(read_pin UV_VERSION)"
archive_name="$(read_pin UV_ARCHIVE_MACOS_X64)"
expected_hash="$(read_pin UV_SHA256_MACOS_X64 | tr '[:upper:]' '[:lower:]')"
member_name="$(read_pin UV_MEMBER_MACOS_X64)"
destination="$destination_dir/$member_name"

echo "uv $version ($archive_name), pinned sha256 $expected_hash"

if [[ -e "$destination" && "$force" -eq 0 ]]; then
  echo "A uv binary is already present; verifying it can still be used."
  if existing_version="$("$destination" --version 2>/dev/null)" && [[ -n "$existing_version" ]]; then
    echo "Keeping $destination ($existing_version). Pass --force to re-download."
    exit 0
  fi
  echo "warning: the existing binary did not run; replacing it." >&2
fi

mkdir -p "$destination_dir"
work="$(mktemp -d "${TMPDIR:-/tmp}/uv-$version.XXXXXX")"
trap 'rm -rf "$work"' EXIT
archive="$work/$archive_name"
url="https://github.com/astral-sh/uv/releases/download/$version/$archive_name"

echo "Downloading $url"
curl -fsSL --retry 3 -o "$archive" "$url"

actual_hash="$(shasum -a 256 "$archive" | awk '{print $1}' | tr '[:upper:]' '[:lower:]')"
if [[ "$actual_hash" != "$expected_hash" ]]; then
  # Never unpack an archive that failed its pin.
  rm -f "$archive"
  printf 'Checksum mismatch for %s.\n  expected %s\n  actual   %s\nThe download was discarded.\n' \
    "$archive_name" "$expected_hash" "$actual_hash" >&2
  exit 1
fi
echo "Checksum verified."

mkdir -p "$work/extract"
tar -xzf "$archive" -C "$work/extract"
# The release tarball holds `uv-x86_64-apple-darwin/uv`; find it rather than
# hard-coding the folder, as the PowerShell script does for the zip.
extracted="$(find "$work/extract" -type f -name "$member_name" | head -n 1)"
if [[ -z "$extracted" ]]; then
  echo "The archive did not contain $member_name." >&2
  exit 1
fi

# Through a temporary name, so an interrupted copy cannot leave a truncated
# binary that the "still runs" check above might later be asked about.
cp "$extracted" "$destination.tmp"
chmod 755 "$destination.tmp"
mv -f "$destination.tmp" "$destination"
if ! placed_version="$("$destination" --version 2>/dev/null)"; then
  echo "Placed $destination, but it does not run on this machine (uv for Intel macOS)." >&2
  exit 1
fi
echo "Placed $destination ($placed_version)"

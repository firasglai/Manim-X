<#
.SYNOPSIS
    Builds a Windows installer locally, without release signing.

.DESCRIPTION
    The release build signs its bundle for the updater, which needs
    TAURI_SIGNING_PRIVATE_KEY. That key lives only in CI, so a plain
    `pnpm tauri:build` fails on a developer machine. This script turns updater
    artifacts off for the local run and builds only the NSIS installer, so the
    loop is: build -> install -> test the first-run wizard -> repeat, with no CI
    round-trip and no release tag.

    The installer it produces is otherwise the real thing: the same bundled
    resources, the same release profile, and (because `workspace_python()` is
    compiled out of release builds) the same runtime resolution a clean machine
    sees. A locally built installer will NOT quietly adopt this repository's
    `.venv`.

.PARAMETER SkipFrontend
    Reuse the existing `apps/desktop/dist` instead of rebuilding it.

.PARAMETER SkipUv
    Do not fetch the bundled `uv`. The app falls back to its pinned download.

.EXAMPLE
    pnpm package:local
#>
[CmdletBinding()]
param(
    [switch]$SkipFrontend,
    [switch]$SkipUv
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

# StrictMode treats reading an unset variable as an error, and $LASTEXITCODE is
# unset until an external program has run. Seed it so the checks below are safe
# on a fresh shell.
$global:LASTEXITCODE = 0

$repoRoot = Split-Path -Parent $PSScriptRoot
$outputDir = Join-Path $repoRoot "dist-local"

Push-Location $repoRoot
try {
    if (-not $SkipUv) {
        Write-Host "==> Ensuring the bundled uv is present" -ForegroundColor Cyan
        # The script throws on any failure, so there is no exit code to test.
        & (Join-Path $PSScriptRoot "fetch-uv.ps1")
    }

    # Say out loud whose licence is about to be compiled in. Bundling the
    # developer licence into a client's installer, or a client's into a build
    # kept locally, is a quiet mistake that only shows up on their machine.
    $bundledLicence = Join-Path $repoRoot "licensing/bundle/licence.json"
    if (Test-Path $bundledLicence) {
        $payload = (Get-Content $bundledLicence -Raw | ConvertFrom-Json).payload
        Write-Host "==> Bundled licence: $($payload.licenseId) - $($payload.customer) - valid to $($payload.validUntil)" -ForegroundColor Yellow
    }
    else {
        Write-Host "==> No bundled licence. The installed app will ask for one on first run." -ForegroundColor Yellow
    }

    # The signing key is CI-only. Clearing it here makes the intent explicit
    # rather than relying on it being unset in the shell.
    $env:TAURI_SIGNING_PRIVATE_KEY = ""
    $env:TAURI_SIGNING_PRIVATE_KEY_PASSWORD = ""

    if (-not $SkipFrontend) {
        Write-Host "==> Building the frontend" -ForegroundColor Cyan
        pnpm build
        if ($LASTEXITCODE -ne 0) { throw "The frontend build failed." }
    }

    Write-Host "==> Building the NSIS installer (unsigned, no updater artifacts)" -ForegroundColor Cyan
    # Updater artifacts require the signing key, so they are switched off for a
    # local build. Everything else matches the release configuration.
    #
    # The patch goes through a file rather than an inline JSON string: Windows
    # argument quoting mangles braces and quotes on the way through pnpm to the
    # Tauri CLI, and a path has nothing to mangle.
    # Written as ASCII, not utf8: Windows PowerShell 5.1 prepends a BOM to
    # `-Encoding utf8`, and a BOM ahead of the opening brace makes the JSON
    # parser reject the file. The patch is pure ASCII, so nothing is lost.
    $configPatch = Join-Path ([System.IO.Path]::GetTempPath()) "evs-local-build-$([guid]::NewGuid()).json"
    '{"bundle":{"createUpdaterArtifacts":false}}' | Set-Content -Path $configPatch -Encoding ascii
    try {
        pnpm --filter "@educational-video-studio/desktop" tauri build --bundles nsis --config $configPatch
        if ($LASTEXITCODE -ne 0) { throw "The Tauri build failed." }
    }
    finally {
        Remove-Item -Force -Path $configPatch -ErrorAction SilentlyContinue
    }

    $bundleRoot = Join-Path $repoRoot "apps/desktop/src-tauri/target/release/bundle/nsis"
    $installer = Get-ChildItem -Path $bundleRoot -Filter "*-setup.exe" -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending |
        Select-Object -First 1
    if (-not $installer) {
        throw "No installer was produced under $bundleRoot."
    }

    New-Item -ItemType Directory -Force -Path $outputDir | Out-Null
    $destination = Join-Path $outputDir "Educational-Video-Studio-local-setup.exe"
    Copy-Item -Path $installer.FullName -Destination $destination -Force

    $sizeMb = [math]::Round($installer.Length / 1MB, 1)
    Write-Host ""
    Write-Host "Installer ready: $destination ($sizeMb MB)" -ForegroundColor Green
    Write-Host ""
    # Read the identifier from the config rather than repeating it. It is what
    # names the app data directory, and a hard-coded copy printed the wrong
    # path for every build after the identifier changed.
    $identifier = (Get-Content (Join-Path $repoRoot "apps/desktop/src-tauri/tauri.conf.json") -Raw | ConvertFrom-Json).identifier
    Write-Host ""
    Write-Host "To test a genuine first run, clear the provisioned runtime first: it" -ForegroundColor Yellow
    Write-Host "survives an app reinstall and would otherwise mask a broken setup:" -ForegroundColor Yellow
    Write-Host "  Remove-Item -Recurse -Force `"$env:APPDATA\$identifier\runtime`"" -ForegroundColor DarkGray
    Write-Host "Or use the wizard's own Repair action, which clears it in place." -ForegroundColor DarkGray
    Write-Host ""
    Write-Host "To test the licence gate from scratch, also clear the stored licence." -ForegroundColor Yellow
    Write-Host "The installed build re-seeds it from the bundled one on next launch:" -ForegroundColor Yellow
    Write-Host "  Remove-Item -Force `"$env:APPDATA\$identifier\licence.json`"" -ForegroundColor DarkGray
}
finally {
    Pop-Location
}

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
    resources, the same release profile, and — because `workspace_python()` is
    compiled out of release builds — the same runtime resolution a clean machine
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

$repoRoot = Split-Path -Parent $PSScriptRoot
$outputDir = Join-Path $repoRoot "dist-local"

Push-Location $repoRoot
try {
    if (-not $SkipUv) {
        Write-Host "==> Ensuring the bundled uv is present" -ForegroundColor Cyan
        & (Join-Path $PSScriptRoot "fetch-uv.ps1")
        if ($LASTEXITCODE -ne 0) { throw "Fetching uv failed." }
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
    $configPatch = '{"bundle":{"createUpdaterArtifacts":false}}'
    pnpm --filter "@educational-video-studio/desktop" tauri build --bundles nsis --config $configPatch
    if ($LASTEXITCODE -ne 0) { throw "The Tauri build failed." }

    $bundleRoot = Join-Path $repoRoot "apps/desktop/src-tauri/target/release/bundle/nsis"
    $installer = Get-ChildItem -Path $bundleRoot -Filter "*-setup.exe" -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending |
        Select-Object -First 1
    if (-not $installer) {
        throw "No installer was produced under $bundleRoot."
    }

    New-Item -ItemType Directory -Force -Path $outputDir | Out-Null
    $destination = Join-Path $outputDir "Manim-X-local-setup.exe"
    Copy-Item -Path $installer.FullName -Destination $destination -Force

    $sizeMb = [math]::Round($installer.Length / 1MB, 1)
    Write-Host ""
    Write-Host "Installer ready: $destination ($sizeMb MB)" -ForegroundColor Green
    Write-Host ""
    Write-Host "To test a genuine first run, clear the provisioned runtime first — it" -ForegroundColor Yellow
    Write-Host "survives an app reinstall and would otherwise mask a broken setup:" -ForegroundColor Yellow
    Write-Host "  Remove-Item -Recurse -Force `"$env:APPDATA\com.educationalvideostudio.desktop\runtime`"" -ForegroundColor DarkGray
    Write-Host "Or use the wizard's own Repair action, which clears it in place." -ForegroundColor DarkGray
}
finally {
    Pop-Location
}

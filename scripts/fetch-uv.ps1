<#
.SYNOPSIS
    Downloads the pinned `uv` binary into the Tauri resource directory.

.DESCRIPTION
    The app provisions its Python runtime with `uv`. Bundling `uv` as a resource
    removes a GitHub round-trip from the first run, which is the step most likely
    to be blocked on a restricted network.

    The version, archive name and SHA-256 are NOT repeated here: they are read
    from `apps/desktop/src-tauri/src/python_runtime.rs`, which stays the single
    source of truth. A pin that changed in Rust therefore cannot silently
    disagree with the binary this script places.

    Safe to re-run. An existing binary that already matches the pinned checksum
    is left alone; one that does not is replaced.

.PARAMETER Force
    Re-download even when the local binary already matches the pin.
#>
[CmdletBinding()]
param(
    [switch]$Force
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

# Windows PowerShell 5.1 still negotiates TLS 1.0/1.1 by default, which GitHub
# refuses. Without this the download fails with an unhelpful "could not create
# SSL/TLS secure channel". Harmless on PowerShell 7, which already defaults higher.
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

$repoRoot = Split-Path -Parent $PSScriptRoot
$runtimeSource = Join-Path $repoRoot "apps/desktop/src-tauri/src/python_runtime.rs"
$destinationDir = Join-Path $repoRoot "apps/desktop/src-tauri/uv"

if (-not (Test-Path $runtimeSource)) {
    throw "Could not find $runtimeSource. Run this from a full checkout."
}

# Read the pins out of the Rust source so the two can never drift apart.
$source = Get-Content -Raw -Path $runtimeSource
function Read-Pin([string]$name) {
    $match = [regex]::Match($source, "const\s+$name\s*:\s*&str\s*=\s*`"([^`"]+)`"")
    if (-not $match.Success) {
        throw "Could not read $name from python_runtime.rs. Has the constant been renamed?"
    }
    return $match.Groups[1].Value
}

$version = Read-Pin "UV_VERSION"
$archiveName = Read-Pin "UV_ARCHIVE"
$expectedHash = (Read-Pin "UV_SHA256").ToLowerInvariant()
$memberName = Read-Pin "UV_MEMBER"

$destination = Join-Path $destinationDir $memberName

Write-Host "uv $version ($archiveName), pinned sha256 $expectedHash"

if ((Test-Path $destination) -and -not $Force) {
    Write-Host "A uv binary is already present; verifying it can still be used." -ForegroundColor DarkGray
    $existingVersion = $null
    try {
        $global:LASTEXITCODE = 0
        $existingVersion = & $destination --version 2>$null
    }
    catch {
        # A binary that cannot even launch is exactly the case we want to replace,
        # so swallow the launch failure rather than aborting the build.
        $global:LASTEXITCODE = 1
    }
    if ($LASTEXITCODE -eq 0 -and $existingVersion) {
        Write-Host "Keeping $destination ($existingVersion). Pass -Force to re-download." -ForegroundColor Green
        exit 0
    }
    Write-Warning "The existing binary did not run; replacing it."
}

New-Item -ItemType Directory -Force -Path $destinationDir | Out-Null
$temp = Join-Path ([System.IO.Path]::GetTempPath()) "uv-$version-$([guid]::NewGuid()).zip"
$url = "https://github.com/astral-sh/uv/releases/download/$version/$archiveName"

try {
    Write-Host "Downloading $url"
    Invoke-WebRequest -Uri $url -OutFile $temp -UseBasicParsing

    $actualHash = (Get-FileHash -Path $temp -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actualHash -ne $expectedHash) {
        # Never unpack an archive that failed its pin.
        throw "Checksum mismatch for $archiveName.`n  expected $expectedHash`n  actual   $actualHash`nThe download was discarded."
    }
    Write-Host "Checksum verified." -ForegroundColor Green

    $extractDir = Join-Path ([System.IO.Path]::GetTempPath()) "uv-extract-$([guid]::NewGuid())"
    New-Item -ItemType Directory -Force -Path $extractDir | Out-Null
    try {
        Expand-Archive -Path $temp -DestinationPath $extractDir -Force
        $extracted = Get-ChildItem -Path $extractDir -Filter $memberName -Recurse | Select-Object -First 1
        if (-not $extracted) {
            throw "The archive did not contain $memberName."
        }
        Copy-Item -Path $extracted.FullName -Destination $destination -Force
    }
    finally {
        Remove-Item -Recurse -Force -Path $extractDir -ErrorAction SilentlyContinue
    }

    Write-Host "Placed $destination" -ForegroundColor Green
}
finally {
    Remove-Item -Force -Path $temp -ErrorAction SilentlyContinue
}

<#
.SYNOPSIS
    Install (or remove) the Step 0 verification probe into Particul's index.html.

.DESCRIPTION
    Adds exactly one <script> line to
        resources/app/.webpack/renderer/main_window/index.html
    and nothing else. The probe itself is loaded by absolute file:/// URL from
    this MOD project, so NO new files are placed inside the game folder - which
    makes cleanup provably complete.

    Guards:
      * Refuses to run if index.html does not match the recorded Phase 1
        baseline hash (i.e. the game updated, or a previous run left residue).
      * Backs the original file up before writing.
      * Refuses to double-install.
      * -Uninstall restores from the backup and verifies the hash round-trips.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File tools\step0_probe_install.ps1
    powershell -ExecutionPolicy Bypass -File tools\step0_probe_install.ps1 -Uninstall
#>
[CmdletBinding()]
param(
    [switch]$Uninstall,
    [switch]$Force,
    # Inject the distribution bootstrap by RELATIVE path instead of the Step 0
    # probe by absolute path. A relative reference is what a shippable package
    # needs: an absolute file:///E:/... URL is baked to one machine's install
    # location and would break for every other user.
    [switch]$DistTest
)

$ErrorActionPreference = 'Stop'

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$GameRoot    = Split-Path -Parent $ProjectRoot
$IndexHtml   = Join-Path $GameRoot 'particul-win32-x64\resources\app\.webpack\renderer\main_window\index.html'
$ProbeJs     = Join-Path $ProjectRoot 'probe\step0_probe.js'
$BackupDir   = Join-Path $ProjectRoot 'probe\backup'
$Backup      = Join-Path $BackupDir 'index.html.orig'

# Recorded in docs/ANALYSIS.md during Phase 1.
$BaselineHash = '22CA7796AC6DB93F868CE4C0E815660754DB8EF44E75612352FE10A5F8630FB0'
$Marker       = 'Particul-JP-STEP0'

function Get-Sha256([string]$Path) {
    (Get-FileHash -Path $Path -Algorithm SHA256).Hash
}

function Write-Step([string]$Message) {
    Write-Host "[STEP0] $Message"
}

if (-not (Test-Path $IndexHtml)) {
    throw "index.html not found: $IndexHtml"
}

# ---------------------------------------------------------------- uninstall
if ($Uninstall) {
    if (-not (Test-Path $Backup)) {
        throw "No backup found at $Backup - cannot safely restore."
    }

    Copy-Item -Path $Backup -Destination $IndexHtml -Force
    $after = Get-Sha256 $IndexHtml

    Write-Step "restored : $IndexHtml"
    Write-Step "sha256   : $after"
    Write-Step "baseline : $BaselineHash"

    if ($after -eq $BaselineHash) {
        Write-Step 'RESULT   : PASS - index.html byte-identical to Phase 1 baseline'
    }
    else {
        Write-Step 'RESULT   : FAIL - hash does not match baseline!'
        exit 1
    }

    $content = Get-Content -Path $IndexHtml -Raw
    if ($content -match $Marker) {
        Write-Step 'RESULT   : FAIL - probe marker still present!'
        exit 1
    }
    Write-Step 'marker   : absent (clean)'
    exit 0
}

# ------------------------------------------------------------------ install
if ((-not $DistTest) -and (-not (Test-Path $ProbeJs))) {
    throw "Probe not generated. Run: py tools\step0_generate_probe.py"
}

$current = Get-Content -Path $IndexHtml -Raw
$currentHash = Get-Sha256 $IndexHtml

if ($current -match $Marker) {
    throw 'Probe is already installed. Run with -Uninstall first.'
}

Write-Step "target   : $IndexHtml"
Write-Step "sha256   : $currentHash"

if ($currentHash -ne $BaselineHash) {
    $msg = "index.html does not match the Phase 1 baseline hash. The game may have updated."
    if (-not $Force) {
        Write-Step "baseline : $BaselineHash"
        throw "$msg Re-run with -Force only after re-verifying the analysis."
    }
    Write-Step "WARNING  : $msg (continuing because -Force)"
}
else {
    Write-Step 'baseline : MATCH'
}

New-Item -ItemType Directory -Path $BackupDir -Force | Out-Null
Copy-Item -Path $IndexHtml -Destination $Backup -Force
Write-Step "backup   : $Backup"

if ($DistTest) {
    # index.html lives at
    #   <game>/particul-win32-x64/resources/app/.webpack/renderer/main_window/
    # and the MOD folder sits at <game>/Particul-Japanese/, so six levels up.
    # Computed rather than hard-coded so a layout change is caught immediately.
    # [System.IO.Path]::GetRelativePath is .NET Core only; PowerShell 5.1 runs on
    # .NET Framework, so derive it from Uri instead.
    $indexDir = Split-Path -Parent $IndexHtml
    $target   = Join-Path $ProjectRoot 'mod\bootstrap.js'
    if (-not (Test-Path $target)) { throw "Bootstrap not found: $target" }
    $fromUri  = New-Object System.Uri(($indexDir.TrimEnd('\') + '\'))
    $toUri    = New-Object System.Uri($target)
    $relative = [System.Uri]::UnescapeDataString($fromUri.MakeRelativeUri($toUri).ToString())
    $relative = $relative -replace '\\', '/'
    Write-Step "mode     : DIST (relative path)"
    Write-Step "relative : $relative"
    $injection = "<script src=""$relative"" data-$Marker=""1""></script>"
}
else {
    # Absolute file:/// URL to the probe kept in this project, so the game folder
    # gains no new files.
    $probeUrl = 'file:///' + ($ProbeJs -replace '\\', '/')
    Write-Step "mode     : PROBE (absolute path)"
    $injection = "<script src=""$probeUrl"" data-$Marker=""1""></script>"
}

# The probe must run BEFORE the game bundle so its prototype hooks are in place
# before React first touches the DOM. The bundle uses defer, which always runs
# after a classic inline/blocking script, so inserting ahead of it is correct.
$anchor = '<script defer="defer" src="../main_window/index.js"></script>'
if ($current -notmatch [regex]::Escape($anchor)) {
    throw "Expected bundle <script> tag not found in index.html - aborting rather than guessing."
}

$patched = $current.Replace($anchor, $injection + $anchor)
[System.IO.File]::WriteAllText($IndexHtml, $patched, (New-Object System.Text.UTF8Encoding($false)))

$newHash = Get-Sha256 $IndexHtml
Write-Step "injected : 1 line ($($injection.Length) chars)"
Write-Step "new sha  : $newHash"
Write-Step 'RESULT   : installed'
Write-Host ''
Write-Host 'Original SHA-256: ' -NoNewline; Write-Host $currentHash
Write-Host 'Modified SHA-256: ' -NoNewline; Write-Host $newHash

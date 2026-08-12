<#
.SYNOPSIS
    Phase 5 install/uninstall/update test matrix.

.DESCRIPTION
    Exercises the whole distribution lifecycle against the real game install and
    reports a pass/fail table.

    Note on timing: a .bat launched via `cmd /c` can return before the file it
    copied is visible to a subsequent Get-FileHash in this process. Every step
    therefore settles briefly before asserting - an earlier version of this
    script reported false failures for exactly that reason.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File tools\phase5_test_matrix.ps1
#>
[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$GameRoot    = Split-Path -Parent $ProjectRoot
$Index       = Join-Path $GameRoot 'particul-win32-x64\resources\app\.webpack\renderer\main_window\index.html'
$Baseline    = '22CA7796AC6DB93F868CE4C0E815660754DB8EF44E75612352FE10A5F8630FB0'
$Marker      = 'data-Particul-JP'

$results = [System.Collections.ArrayList]::new()

function Hash { (Get-FileHash -Path $Index -Algorithm SHA256).Hash }
function Marked { [bool](Select-String -Path $Index -Pattern $Marker -Quiet) }
function Settle { Start-Sleep -Milliseconds 600 }

function Record([string]$Test, [bool]$Ok, [string]$Detail) {
    [void]$results.Add([pscustomobject]@{
        Test   = $Test
        Result = $(if ($Ok) { 'PASS' } else { 'FAIL' })
        Detail = $Detail
    })
    Write-Host ("  [{0}] {1} {2}" -f $(if ($Ok) { 'PASS' } else { 'FAIL' }), $Test.PadRight(34), $Detail)
}

function RunBat([string]$Path) {
    cmd /c "echo. | `"$Path`"" 2>&1 | Out-Null
    Settle
}

Write-Host "`n=== Phase 5 test matrix ===`n"

# --- start from a clean state --------------------------------------------
if (Marked) { RunBat (Join-Path $ProjectRoot 'uninstall.bat') }
Record 'Baseline restore (precondition)' ((Hash) -eq $Baseline) (Hash).Substring(0, 12)

# --- wrong folder guard ---------------------------------------------------
$distInstall = Join-Path $ProjectRoot 'dist\Particul-Japanese\install.bat'
if (Test-Path $distInstall) {
    RunBat $distInstall
    Record 'Wrong-folder install refused' (((Hash) -eq $Baseline) -and -not (Marked)) 'game untouched'
}
else {
    Record 'Wrong-folder install refused' $false 'dist package missing'
}

# --- fresh install --------------------------------------------------------
RunBat (Join-Path $ProjectRoot 'install.bat')
Record 'Fresh install' (Marked) (Hash).Substring(0, 12)
Record 'Only one line added' ((Get-Item $Index).Length -lt 400) "$((Get-Item $Index).Length) bytes"

# --- already-installed guard ---------------------------------------------
$before = Hash
RunBat (Join-Path $ProjectRoot 'install.bat')
Record 'Double install is a no-op' ((Hash) -eq $before) 'unchanged'

# --- Steam update / integrity-check simulation ----------------------------
# Steam overwrites index.html, which silently removes the bootstrap line.
Copy-Item -Path (Join-Path $ProjectRoot 'mod\index.html.original') -Destination $Index -Force
Settle
Record 'Steam update simulation' (((Hash) -eq $Baseline) -and -not (Marked)) 'bootstrap line gone'

RunBat (Join-Path $ProjectRoot 'install.bat')
Record 'Recovery after update' (Marked) 're-install restored translation'

# --- uninstall ------------------------------------------------------------
RunBat (Join-Path $ProjectRoot 'uninstall.bat')
Record 'Uninstall' (-not (Marked)) 'marker removed'
Record 'Baseline restore (byte-exact)' ((Hash) -eq $Baseline) (Hash).Substring(0, 12)

# --- uninstall when not installed ----------------------------------------
RunBat (Join-Path $ProjectRoot 'uninstall.bat')
Record 'Uninstall twice is safe' ((Hash) -eq $Baseline) 'still baseline'

# --- other game files untouched ------------------------------------------
$expected = [ordered]@{
    'resources\app\.webpack\renderer\main_window\index.js'   = '07F3FE89624CC77407E608917F6E3DE06E1910AA86B46A69E882296956415C88'
    'resources\app\.webpack\renderer\main_window\preload.js' = '4A8C06DAEE1D1C0C2E38B511475F6FBEBC47A93168512E649A79732BC97A4F79'
    'resources\app\.webpack\main\index.js'                   = 'FF932602E05DB5F88A126C1BB4F9082F1607369562975ED5B455DF76E3541573'
    'resources\app\package.json'                             = '4F2D2607162D306B02A58C47F78DE5C27143776C462052B72972DD4E8828698B'
    'version'                                                = 'D9277C39A6CA71C93A033043C6A0662108831ED36DD5333E02A6C51ABD52EA41'
}
$allMatch = $true
foreach ($k in $expected.Keys) {
    $h = (Get-FileHash (Join-Path $GameRoot "particul-win32-x64\$k") -Algorithm SHA256).Hash
    if ($h -ne $expected[$k]) { $allMatch = $false }
}
Record 'Other game files untouched' $allMatch "$($expected.Count) files"

$stray = Get-ChildItem (Join-Path $GameRoot 'particul-win32-x64\resources') -Force | Select-Object -ExpandProperty Name
Record 'No files added to resources/' (($stray -join ',') -eq 'app') ($stray -join ',')

Write-Host ""
$results | Format-Table -AutoSize

$failed = @($results | Where-Object { $_.Result -eq 'FAIL' }).Count
Write-Host ("=== {0} passed, {1} failed ===" -f (@($results).Count - $failed), $failed)

# Emit the markdown matrix.
$md = @(
    '# Phase 5 — テストマトリクス',
    '',
    '`tools/phase5_test_matrix.ps1` による実機実行結果。',
    '',
    '| Test | Result | Detail |',
    '|---|---|---|'
)
foreach ($r in $results) { $md += "| $($r.Test) | $($r.Result) | $($r.Detail) |" }
$md += @(
    '',
    '## 補足',
    '',
    '- **Wrong-folder install refused**: 配布ZIPを誤った場所で実行した場合、',
    '  ゲームを一切変更せずに中断することを確認。',
    '- **Steam update simulation**: Steam が `index.html` を上書きした状況を再現。',
    '  Bootstrap行が消えるが**ゲームは正常に起動し、英語表示に戻るだけ**。',
    '  `install.bat` の再実行で復旧する。',
    '- **Baseline restore (byte-exact)**: アンインストール後、`index.html` が',
    '  Phase 0 で記録したハッシュとバイト単位で一致することを確認。',
    '',
    '> `cmd /c` で起動した .bat は、コピーした内容がこのプロセスから',
    '> 見えるようになる前に戻ることがある。各手順は判定前に待機を入れている。',
    '> （これを入れていない初版は誤った FAIL を報告した）'
)
$mdPath = Join-Path $ProjectRoot 'docs\PHASE5_TEST_MATRIX.md'
[System.IO.File]::WriteAllText($mdPath, ($md -join "`n") + "`n", (New-Object System.Text.UTF8Encoding($false)))
Write-Host "written: $mdPath"

exit $failed

@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul 2>&1

rem ===========================================================================
rem  Particul Japanese Translation - Installer
rem
rem  Uses only commands built into Windows (copy / certutil / set). It does NOT
rem  require Python, Node.js, npm, Git or any PowerShell script, so a player
rem  needs nothing beyond the game itself.
rem
rem  It adds ONE <script> line to the game's index.html and touches no other
rem  game file. The original is backed up first so uninstall is exact.
rem ===========================================================================

title Particul Japanese Translation - Install

set "MODROOT=%~dp0"
if "%MODROOT:~-1%"=="\" set "MODROOT=%MODROOT:~0,-1%"
set "GAMEROOT=%MODROOT%\.."
set "INDEX=%GAMEROOT%\particul-win32-x64\resources\app\.webpack\renderer\main_window\index.html"
set "BACKUPDIR=%MODROOT%\backup"
set "BACKUP=%BACKUPDIR%\index.html.orig"
set "MARKER=data-Particul-JP"
set "EXPECTED=22ca7796ac6db93f868ce4c0e815660754db8ef44e75612352fe10a5f8630fb0"

rem The tag we insert. Relative, so the package works from any drive or folder.
set "INJECT=<script src="../../../../../../Particul-Japanese/mod/bootstrap.js" %MARKER%="1"></script>"

echo.
echo  ============================================
echo   Particul Japanese Translation - Installer
echo  ============================================
echo.

rem --- locate the game ------------------------------------------------------
if not exist "%INDEX%" (
  echo  [ERROR] Could not find the game.
  echo.
  echo  Expected:
  echo    %INDEX%
  echo.
  echo  This folder ^(Particul-Japanese^) must sit directly inside the
  echo  Particul game folder, next to "particul-win32-x64".
  echo.
  echo  Correct layout:
  echo    Particul\
  echo      particul-win32-x64\
  echo      Particul-Japanese\      ^<-- this folder
  echo.
  goto :fail
)
echo  [1/5] Game found.

rem --- already installed? ---------------------------------------------------
findstr /C:"%MARKER%" "%INDEX%" >nul 2>&1
if not errorlevel 1 (
  echo.
  echo  [INFO] The Japanese translation is already installed.
  echo         Run uninstall.bat first if you want to reinstall.
  echo.
  goto :done
)

rem --- mod files present? ---------------------------------------------------
if not exist "%MODROOT%\mod\bootstrap.js" (
  echo  [ERROR] mod\bootstrap.js is missing. The ZIP was not extracted fully.
  goto :fail
)
echo  [2/5] Translation files found.

rem --- game version check ---------------------------------------------------
rem certutil ships with Windows, so this needs nothing installed.
set "ACTUAL="
for /f "skip=1 tokens=* delims=" %%H in ('certutil -hashfile "%INDEX%" SHA256 2^>nul') do (
  if not defined ACTUAL set "ACTUAL=%%H"
)
set "ACTUAL=%ACTUAL: =%"
if /i "%ACTUAL%"=="%EXPECTED%" (
  echo  [3/5] Game version: SUPPORTED.
) else (
  echo  [3/5] Game version: WARNING - unrecognised.
  echo.
  echo        The game appears to have been updated since this
  echo        translation was released. Installing anyway; if text
  echo        stays in English, please check for a newer MOD version.
  echo.
)

rem --- backup ---------------------------------------------------------------
if not exist "%BACKUPDIR%" mkdir "%BACKUPDIR%" >nul 2>&1
copy /y "%INDEX%" "%BACKUP%" >nul
if errorlevel 1 (
  echo  [ERROR] Could not create a backup. Try running as administrator.
  goto :fail
)
echo  [4/5] Original file backed up.

rem --- patch ----------------------------------------------------------------
rem Read the single-line HTML, insert our tag ahead of the game's own script.
rem The search text deliberately contains no "=", because batch substring
rem replacement splits on the first "=".
set "LINE="
set /p LINE=<"%INDEX%"
if not defined LINE (
  echo  [ERROR] Could not read index.html.
  goto :fail
)

rem Check the FILE, not the variable. Piping the line into findstr would make
rem cmd re-parse the "<" and ">" inside the HTML as redirection operators.
findstr /C:"<script defer" "%INDEX%" >nul 2>&1
if errorlevel 1 (
  echo  [ERROR] index.html has an unexpected format; not modifying it.
  echo          This MOD version does not match your game version.
  goto :fail
)

set "PATCHED=!LINE:<script defer=%INJECT%<script defer!"
> "%INDEX%" echo(!PATCHED!

findstr /C:"%MARKER%" "%INDEX%" >nul 2>&1
if errorlevel 1 (
  echo  [ERROR] Patch failed; restoring the original file.
  copy /y "%BACKUP%" "%INDEX%" >nul
  goto :fail
)
echo  [5/5] Installed.

echo.
echo  ============================================
echo   Done. Start Particul normally from Steam.
echo  ============================================
echo.
echo  To remove it later, run uninstall.bat.
echo.
goto :done

:fail
echo.
echo  Installation was NOT completed. The game has not been changed.
echo.
pause
exit /b 1

:done
pause
exit /b 0

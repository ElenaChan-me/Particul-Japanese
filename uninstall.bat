@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul 2>&1

rem ===========================================================================
rem  Particul Japanese Translation - Uninstaller
rem
rem  Restores the game's original index.html from the backup made at install
rem  time, so the game returns to a byte-identical state. If the backup is
rem  missing it falls back to stripping the injected tag out of the line.
rem
rem  Uses only commands built into Windows.
rem ===========================================================================

title Particul Japanese Translation - Uninstall

set "MODROOT=%~dp0"
if "%MODROOT:~-1%"=="\" set "MODROOT=%MODROOT:~0,-1%"
set "GAMEROOT=%MODROOT%\.."
set "INDEX=%GAMEROOT%\particul-win32-x64\resources\app\.webpack\renderer\main_window\index.html"
set "BACKUP=%MODROOT%\backup\index.html.orig"
set "MARKER=data-Particul-JP"

echo.
echo  ==============================================
echo   Particul Japanese Translation - Uninstaller
echo  ==============================================
echo.

if not exist "%INDEX%" (
  echo  [ERROR] Could not find the game at:
  echo    %INDEX%
  goto :fail
)

findstr /C:"%MARKER%" "%INDEX%" >nul 2>&1
if errorlevel 1 (
  echo  [INFO] The translation is not currently installed.
  echo         Nothing to do.
  echo.
  goto :done
)

if exist "%BACKUP%" (
  copy /y "%BACKUP%" "%INDEX%" >nul
  if errorlevel 1 (
    echo  [ERROR] Could not restore. Try running as administrator.
    goto :fail
  )
  echo  [1/2] Original file restored from backup.
) else (
  rem No backup. Rather than attempt fragile string surgery on the game's file
  rem - which risks leaving it half-edited and unlaunchable - rebuild it from
  rem the known-good original. index.html is a small, fixed file, so shipping
  rem the exact bytes is safer than editing them.
  echo  [1/2] Backup missing - restoring the original file contents.
  if not exist "%MODROOT%\mod\index.html.original" (
    echo.
    echo  [ERROR] No backup and no reference copy available.
    echo.
    echo          Please restore the game through Steam instead:
    echo            Steam Library -^> Particul -^> Properties
    echo            -^> Installed Files -^> Verify integrity of game files
    echo.
    goto :fail
  )
  copy /y "%MODROOT%\mod\index.html.original" "%INDEX%" >nul
  if errorlevel 1 (
    echo  [ERROR] Could not write to the game folder. Try running as administrator.
    goto :fail
  )
)

findstr /C:"%MARKER%" "%INDEX%" >nul 2>&1
if not errorlevel 1 (
  echo  [ERROR] The translation tag is still present. Please verify game files
  echo          through Steam ^(Properties -^> Installed Files -^> Verify^).
  goto :fail
)
echo  [2/2] Removed.

echo.
echo  ==============================================
echo   Done. Particul is back to its original state.
echo  ==============================================
echo.
echo  You may now delete the Particul-Japanese folder.
echo.
goto :done

:fail
echo.
pause
exit /b 1

:done
pause
exit /b 0

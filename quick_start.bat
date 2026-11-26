@echo off
rem ==========================================================================
rem  ShimmyCAD MCP - QUICK START, in plain English
rem ==========================================================================
rem
rem  WHO IS THIS FOR?
rem    People who have the whole project folder (the source code).
rem    If you only downloaded the release zip, you do NOT need this file.
rem    Use "1 Install AutoCAD plugin.bat" and "2 ShimmyCAD.mcpb" from the zip.
rem
rem  WHAT DOES IT DO?  Five steps. A step that is already done is skipped.
rem    1. Finds AutoCAD on this PC.
rem    2. Sets up Python inside this project folder (the ".venv" folder).
rem       If it was set up for a different folder, it points it back here.
rem    3. Builds the AutoCAD plugin (ShimmyBridge.dll), if there is none yet.
rem       It does NOT rebuild after you change the plugin code.
rem       For that, use tools\reload_cad_2026.bat or reload_cad_2027.bat.
rem    4. Connects the project to Claude Code. If Claude Code is connected to
rem       another folder, it ASKS before changing that. Type y to say yes.
rem       Claude Desktop is not set up here: see README.md.
rem    5. Opens AutoCAD, loads the plugin and types SHIMMYSTART for you.
rem       If any AutoCAD is already open, it only tells you what to type.
rem
rem  HOW TO RUN IT
rem    Double-click it                  uses AutoCAD 2027
rem    quick_start.bat 2026             uses AutoCAD 2026
rem    quick_start.bat check            only reports. Changes nothing.
rem    quick_start.bat 2026 check       the same, for AutoCAD 2026
rem    A double-click always means 2027. For 2026, type the command in a
rem    terminal window opened in this folder.
rem
rem  BEFORE YOU RUN IT
rem    - Save your drawings and close AutoCAD.
rem    - Unsure? Run it with "check" first.
rem    - You need: AutoCAD, 64-bit Python 3.10 or newer, and (to build the
rem      plugin) the .NET 10 SDK. The first run needs the internet.
rem
rem  GOOD TO KNOW
rem    - If you say y in step 4, the old Claude Code connection is removed and
rem      a new one is made. Extra settings on the old one (for example allowed
rem      drawing folders) are not copied over. Add them again.
rem    - Do not also install the release plugin on this PC. AutoCAD would
rem      load two copies.
rem    - If something fails, see docs\TROUBLESHOOTING.md.
rem ==========================================================================
setlocal

set "YEAR=2027"
set "CHECK="
:args
if "%~1"=="" goto argsdone
if /I "%~1"=="check" (set "CHECK=1") else (set "YEAR=%~1")
shift
goto args
:argsdone

set "ROOT=%~dp0"
set "PY=%ROOT%.venv\Scripts\python.exe"
set "ACAD_DIR=C:\Program Files\Autodesk\AutoCAD %YEAR%"
set "OUT=Release"
if "%YEAR%"=="2026" set "OUT=Release-2026"
set "DLL=%ROOT%plugin\ShimmyBridge\bin\%OUT%\net10.0-windows\ShimmyBridge.dll"
set "SCR=%TEMP%\shimmy_quick_start.scr"

echo ShimmyCAD MCP quick start (AutoCAD %YEAR%)
if defined CHECK echo CHECK MODE: nothing will be changed.
echo.

echo [1/5] AutoCAD
if exist "%ACAD_DIR%\acad.exe" goto acad_ok
echo   MISSING: acad.exe not found in "%ACAD_DIR%".
goto fail
:acad_ok
echo   OK

echo [2/5] Python environment
if exist "%PY%" goto venv_exists
if defined CHECK echo   TODO: .venv will be created.& goto step3
py -3 -c "import struct,sys; sys.exit(0 if struct.calcsize('P')==8 and sys.version_info>=(3,10) else 1)"
if errorlevel 1 echo   MISSING: 64-bit Python 3.10 or newer. Install it from python.org.& goto fail
py -3 -m venv "%ROOT%.venv"
if errorlevel 1 goto fail
:venv_exists
rem The package must be installed from THIS folder. A copied or moved .venv still points at the old one.
"%PY%" -I -c "import os,sys,shimmy_acad; sys.exit(0 if os.path.samefile(os.path.dirname(shimmy_acad.__file__), sys.argv[1]) else 1)" "%ROOT%server\shimmy_acad" >nul 2>&1
if not errorlevel 1 echo   OK& goto step3
if defined CHECK echo   TODO: the server is missing from .venv, or .venv points at another folder.& goto step3
echo   Installing the server into .venv ...
pushd "%ROOT%"
"%PY%" -m pip install -q -e ".[test,guide]"
set "RESULT=%ERRORLEVEL%"
popd
if not "%RESULT%"=="0" echo   FAILED: pip install. If the folder was moved, delete .venv and run this again.& goto fail

:step3
echo [3/5] Plugin DLL
if exist "%DLL%" goto dll_ok
if defined CHECK echo   TODO: the plugin will be built.& goto step4
where dotnet >nul 2>&1
if errorlevel 1 echo   MISSING: .NET 10 SDK. Run: winget install Microsoft.DotNet.SDK.10& goto fail
echo   Building ...
dotnet build "%ROOT%plugin\ShimmyBridge\ShimmyBridge.csproj" -c Release -p:AcadYear=%YEAR% --nologo -v quiet
if errorlevel 1 echo   FAILED: build. See the errors above.& goto fail
if not exist "%DLL%" echo   FAILED: the build finished but the DLL was not found.& goto fail
:dll_ok
echo   OK (delete the plugin bin folder, or use tools\reload_cad_%YEAR%.bat, to rebuild)

:step4
echo [4/5] Claude Code link
where claude >nul 2>&1
if errorlevel 1 goto no_claude
rem The server used to be registered under another name. Offer to remove that entry, so that there are not two.
set "OLD_NAME=shimmy-acad2027"
call claude mcp get %OLD_NAME% >nul 2>&1
if errorlevel 1 goto new_name
echo   WARNING: Claude Code still has the old entry %OLD_NAME%.
if defined CHECK goto new_name
set "ANSWER=N"
set /p "ANSWER=  Remove the old entry? [y/N] "
if /I "%ANSWER%"=="y" call claude mcp remove %OLD_NAME% -s user
:new_name
call claude mcp get shimmycad-mcp > "%TEMP%\shimmy_mcp_get.txt" 2>&1
if errorlevel 1 goto register
powershell -NoProfile -Command "$t = (Get-Content -Raw (Join-Path $env:TEMP 'shimmy_mcp_get.txt')).Replace('/','\'); if ($t.ToLower().Contains($env:PY.ToLower())) { exit 0 } else { exit 1 }"
if not errorlevel 1 echo   OK& goto step5
echo   WARNING: Claude Code has shimmycad-mcp registered from another folder.
if defined CHECK goto step5
set "ANSWER=N"
set /p "ANSWER=  Point it at this folder instead? [y/N] "
if /I not "%ANSWER%"=="y" echo   Left unchanged.& goto step5
call claude mcp remove shimmycad-mcp -s user
:register
if defined CHECK echo   TODO: shimmycad-mcp will be registered.& goto step5
call claude mcp add --scope user shimmycad-mcp -- "%PY%" -m shimmy_acad
if errorlevel 1 echo   FAILED: claude mcp add.& goto fail
echo   Registered. Restart any open Claude Code session.
goto step5
:no_claude
echo   Claude Code not found. For Claude Desktop, see "Link with Claude" in README.md.

:step5
echo [5/5] AutoCAD with the plugin
if defined CHECK echo   Skipped in check mode.& goto done
tasklist /FI "IMAGENAME eq acad.exe" 2>nul | find /I "acad.exe" >nul
if errorlevel 1 goto launch
echo   AutoCAD is already open. In AutoCAD type NETLOAD, pick this file, then type SHIMMYSTART:
echo   "%DLL%"
goto done
:launch
> "%SCR%" echo NETLOAD
>> "%SCR%" echo "%DLL%"
>> "%SCR%" echo SHIMMYSTART
start "" "%ACAD_DIR%\acad.exe" /b "%SCR%"
echo   Starting. If AutoCAD asks about loading the DLL, allow it. Wait for the bridge port message.

:done
echo.
echo Done. Next: in Claude, ask it to run acad_ping and acad_status.
if not defined CHECK pause
exit /b 0

:fail
echo.
echo Stopped. See docs\TROUBLESHOOTING.md.
if not defined CHECK pause
exit /b 1

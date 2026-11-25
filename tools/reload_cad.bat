@echo off
rem Shared reload script. Use reload_cad_2026.bat or reload_cad_2027.bat.
rem Closes that year's AutoCAD, rebuilds the plugin for that year, reopens it, then runs NETLOAD and SHIMMYSTART.
rem Usage:  reload_cad.bat YEAR [buildonly]     buildonly: build and stop; AutoCAD is not closed or started.
setlocal

set "YEAR=%~1"
if "%YEAR%"=="2026" goto year_ok
if "%YEAR%"=="2027" goto year_ok
echo Usage: reload_cad.bat 2026^|2027 [buildonly]
exit /b 1

:year_ok
set "ACAD_EXE=C:\Program Files\Autodesk\AutoCAD %YEAR%\acad.exe"
set "PROJECT=%~dp0..\plugin\ShimmyBridge\ShimmyBridge.csproj"
set "OUT=Release"
if "%YEAR%"=="2026" set "OUT=Release-2026"
set "DLL=%~dp0..\plugin\ShimmyBridge\bin\%OUT%\net10.0-windows\ShimmyBridge.dll"
set "SCR=%TEMP%\shimmy_startup_%YEAR%.scr"

if not exist "%ACAD_EXE%" echo AutoCAD %YEAR% was not found at "%ACAD_EXE%".& goto fail
if /I "%~2"=="buildonly" goto build

echo [1/4] Closing AutoCAD %YEAR%. Save your drawings first. AutoCAD asks about unsaved changes.
pause
rem Only this year's AutoCAD is asked to close. Other years stay open.
powershell -NoProfile -Command "Get-Process acad -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $env:ACAD_EXE } | ForEach-Object { [void]$_.CloseMainWindow() }"
set /a WAIT=0
:waitclose
powershell -NoProfile -Command "if (Get-Process acad -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $env:ACAD_EXE }) { exit 1 }"
if not errorlevel 1 goto build
set /a WAIT+=1
if %WAIT% GEQ 60 echo AutoCAD %YEAR% is still open. A save prompt may be waiting. Close it by hand and run this again.& goto fail
timeout /t 2 /nobreak >nul
goto waitclose

:build
echo [2/4] Building the plugin for AutoCAD %YEAR% ...
dotnet build "%PROJECT%" -c Release -p:AcadYear=%YEAR% --nologo -v quiet
if errorlevel 1 echo Build failed. Fix the errors above, then run this again.& goto fail
if not exist "%DLL%" echo The build finished but the DLL was not found at "%DLL%".& goto fail
echo       Built: %DLL%
if /I "%~2"=="buildonly" exit /b 0

echo [3/4] Writing the startup script (NETLOAD and SHIMMYSTART) ...
> "%SCR%" echo NETLOAD
>> "%SCR%" echo "%DLL%"
>> "%SCR%" echo SHIMMYSTART

echo [4/4] Reopening AutoCAD %YEAR% ...
start "" "%ACAD_EXE%" /b "%SCR%"
echo Done. Check the AutoCAD command line for the Shimmy bridge port.
timeout /t 5 >nul
exit /b 0

:fail
if /I not "%~2"=="buildonly" pause
exit /b 1

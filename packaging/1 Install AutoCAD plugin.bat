@echo off
rem Copies the ShimmyCAD plugin into AutoCAD's per-user plug-in folder, so that AutoCAD loads it at start-up.
rem Changes only %APPDATA%\Autodesk\ApplicationPlugins\ShimmyBridge.bundle. No administrator rights needed.
setlocal
set "SOURCE=%~dp0ShimmyBridge.bundle"
set "TARGET=%APPDATA%\Autodesk\ApplicationPlugins\ShimmyBridge.bundle"

if not exist "%SOURCE%\PackageContents.xml" echo Unzip the whole download first, then run this file from the unzipped folder.& goto fail

tasklist /FI "IMAGENAME eq acad.exe" 2>nul | find /I "acad.exe" >nul
if not errorlevel 1 echo AutoCAD is open. Save your work, close AutoCAD, then run this file again.& goto fail

echo Installing to "%TARGET%" ...
if exist "%TARGET%" rmdir /s /q "%TARGET%"
if exist "%TARGET%" echo Could not replace the old plugin. Close AutoCAD and try again.& goto fail
xcopy "%SOURCE%" "%TARGET%\" /e /i /q /y >nul
if errorlevel 1 echo The copy failed.& goto fail
rem Windows marks downloaded files as blocked. Remove that mark from the installed copy only.
powershell -NoProfile -Command "Get-ChildItem -LiteralPath $env:TARGET -Recurse -File | Unblock-File"

echo.
echo Done. Next:
echo   1. Double-click "2 ShimmyCAD.mcpb" to add ShimmyCAD to Claude Desktop.
echo   2. Open AutoCAD and type SHIMMYSTART.
echo If AutoCAD warns about an unsigned file, load it only if you got this download from the official project.
echo.
if not "%~1"=="quiet" pause
exit /b 0

:fail
if not "%~1"=="quiet" pause
exit /b 1

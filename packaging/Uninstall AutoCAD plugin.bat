@echo off
rem Removes the ShimmyCAD plugin from AutoCAD. Remove the Claude side in Claude Desktop, under Settings > Extensions.
setlocal
set "TARGET=%APPDATA%\Autodesk\ApplicationPlugins\ShimmyBridge.bundle"

tasklist /FI "IMAGENAME eq acad.exe" 2>nul | find /I "acad.exe" >nul
if not errorlevel 1 echo AutoCAD is open. Save your work, close AutoCAD, then run this file again.& goto done
if not exist "%TARGET%" echo The plugin is not installed.& goto done
rmdir /s /q "%TARGET%"
if exist "%TARGET%" echo Could not remove "%TARGET%".& goto done
echo The AutoCAD plugin was removed.

:done
if not "%~1"=="quiet" pause

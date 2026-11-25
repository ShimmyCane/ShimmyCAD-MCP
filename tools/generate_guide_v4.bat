@echo off
rem Generate a new MCP Guide set with the staged builder (make_guide_dwg_v4.py, DRAFT).
rem AutoCAD must be open with the ShimmyBridge plugin loaded (SHIMMYSTART).
rem Each run writes a run note under Test\YYMMDD\scratch\ and checkpoints after every stage.
rem Usage: generate_guide_v4.bat            (next unused V2 label is picked automatically)
rem        generate_guide_v4.bat V2.19      (use a specific label)

setlocal enabledelayedexpansion

set "LABEL=%1"

cd /d "%~dp0.."
set "PROJECT_ROOT=%CD%"
set "PYTHON=%PROJECT_ROOT%\.venv\Scripts\python.exe"
set "SCRIPT=%PROJECT_ROOT%\tools\make_guide_dwg_v4.py"

echo.
echo ========================================
echo MCP Guide Generator (staged builder, v4 draft)
echo ========================================
if "%LABEL%"=="" (echo Label: next unused V2 label, picked automatically) else (echo Label: %LABEL%)
echo.

if not exist "%PYTHON%" (
  echo ERROR: the project's Python environment is missing: %PYTHON%
  pause
  exit /b 1
)

set "ACAD_RUNNING="
for %%P in (acad.exe) do (
  tasklist /FI "IMAGENAME eq %%P" 2>nul | find /I "%%P" >nul && set "ACAD_RUNNING=1"
)
if not defined ACAD_RUNNING (
  echo ERROR: AutoCAD is not running. Start it, open a drawing, type SHIMMYSTART, then run this again.
  pause
  exit /b 1
)

cd /d "%PROJECT_ROOT%"
"%PYTHON%" "%SCRIPT%" %LABEL%
if errorlevel 1 (
  echo.
  echo ERROR: the guide did not finish. Read the run note under Test\YYMMDD\scratch\ for the stage.
  pause
  exit /b 1
)

echo.
echo Done. The DWG and PDF are under Test\YYMMDD (names printed above).
pause

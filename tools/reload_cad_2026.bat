@echo off
rem Rebuild the plugin for AutoCAD 2026 and reopen it. Save your drawings first. Add "buildonly" to only build.
call "%~dp0reload_cad.bat" 2026 %*

@echo off
rem P01 hands-free demonstration: double-click this file (Docker Desktop must be running).
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0demo.ps1" %*
echo.
pause

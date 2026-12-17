@echo off
rem Starts the Windows installer. No administrator rights needed.
title J.A.R.V.I.S. installer
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install-windows.ps1" %*
set "RESULT=%errorlevel%"
if "%~1"=="" pause
exit /b %RESULT%

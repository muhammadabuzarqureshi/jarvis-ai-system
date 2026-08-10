@echo off
title Launching JARVIS Chat...
cd /d "%~dp0"

:: Start Ollama if not running
tasklist | findstr /i "ollama.exe" >nul
if errorlevel 1 (
    echo Starting Ollama server...
    start "" "%USERPROFILE%\AppData\Local\Programs\Ollama\ollama.exe" serve
    timeout /t 5 >nul
)

:: Launch Chat app using portable Python
"%CD%\python_env\python.exe" "%CD%\app\jarvis_chat.py"
pause

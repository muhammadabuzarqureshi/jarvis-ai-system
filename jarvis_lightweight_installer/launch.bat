@echo off
rem Starts the J.A.R.V.I.S. terminal chat with the Python of this folder.
title J.A.R.V.I.S.
setlocal
set "PATH=%PATH%;%LOCALAPPDATA%\Programs\Ollama"
curl -fs http://127.0.0.1:11434 >nul 2>&1
if not errorlevel 1 goto start
where ollama >nul 2>&1
if errorlevel 1 (
  echo Ollama is not installed. Get it from https://ollama.com/download
) else (
  echo Starting Ollama...
  start "Ollama" /min ollama serve
)
:start
"%~dp0python\python.exe" "%~dp0app\jarvis_chat.py" %*
if errorlevel 1 pause

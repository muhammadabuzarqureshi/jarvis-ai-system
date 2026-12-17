@echo off
rem Downloads Ollama models: download_models.bat [model ...]
title J.A.R.V.I.S. models
setlocal
set "PATH=%PATH%;%LOCALAPPDATA%\Programs\Ollama"
where ollama >nul 2>&1
if errorlevel 1 (
  echo Ollama is not installed. Get it from https://ollama.com/download
  exit /b 1
)
curl -fs http://127.0.0.1:11434 >nul 2>&1
if errorlevel 1 (
  start "Ollama" /min ollama serve
  ping -n 6 127.0.0.1 >nul
)
set "MODELS=%*"
if not defined MODELS set "MODELS=qwen2.5-coder:1.5b"
set "FAILED="
for %%m in (%MODELS%) do (
  echo Downloading %%m...
  ollama pull %%m || set "FAILED=1"
)
if defined FAILED (
  echo A download failed. Please check the internet connection and try again.
  exit /b 1
)
echo Done.

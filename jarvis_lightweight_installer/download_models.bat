@echo off
title JARVIS Model Downloader
echo ====================================================
echo      J.A.R.V.I.S. AI Model Downloader
echo ====================================================
echo.
echo Launching local Ollama server...

:: Start Ollama if not running
tasklist | findstr /i "ollama.exe" >nul
if errorlevel 1 (
    start "" "%USERPROFILE%\AppData\Local\Programs\Ollama\ollama.exe" serve
    timeout /t 5 >nul
)

set "OLLAMA_CMD=%USERPROFILE%\AppData\Local\Programs\Ollama\ollama.exe"
set MODELS=qwen2.5-coder:1.5b llama3:8b gemma2:9b phi4:latest deepseek-r1:14b qwen2.5-coder:14b

for %%m in (%MODELS%) do (
    echo.
    echo ====================================================
    echo Downloading model: %%m ...
    echo ====================================================
    "%OLLAMA_CMD%" pull %%m
)

echo.
echo All models downloaded successfully!

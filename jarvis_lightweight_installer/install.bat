@echo off
rem Sets up this folder: Ollama, a model and a desktop shortcut.
rem install.bat /auto  asks nothing (used by the setup program)
title J.A.R.V.I.S. setup
setlocal
cd /d "%~dp0"
set "PATH=%PATH%;%LOCALAPPDATA%\Programs\Ollama"

echo [1/3] Ollama
where ollama >nul 2>&1
if not errorlevel 1 (
  echo       Already installed.
  goto models
)
if not exist "ollama\OllamaSetup.exe" (
  echo       Not installed. Get it from https://ollama.com/download
  goto shortcut
)
start "" /wait "ollama\OllamaSetup.exe" /VERYSILENT /NORESTART
echo       Installed.

:models
echo [2/3] AI model
if exist "models" (
  xcopy /E /I /Y /Q "models" "%USERPROFILE%\.ollama\models" >nul
  echo       Copied.
) else (
  call "%~dp0download_models.bat"
)

:shortcut
echo [3/3] Desktop shortcut
if /i "%~1"=="/auto" goto done
set "JARVIS_DIR=%CD%"
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\JARVIS Chat.lnk');$s.TargetPath=$env:JARVIS_DIR+'\launch.bat';$s.WorkingDirectory=$env:JARVIS_DIR;$s.IconLocation=$env:JARVIS_DIR+'\jarvis_icon.ico';$s.Save()"
echo       Created.

:done
echo.
echo J.A.R.V.I.S. is ready. Start it with the desktop shortcut or launch.bat.
if /i not "%~1"=="/auto" pause
exit /b 0

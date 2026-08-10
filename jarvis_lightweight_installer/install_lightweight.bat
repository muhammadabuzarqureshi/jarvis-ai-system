@echo off
title JARVIS Setup
echo ====================================================
echo      J.A.R.V.I.S. Windows Installer
echo ====================================================
echo.

:: 1. Install Ollama
echo [1/4] Installing Ollama for Windows...
if exist "ollama\OllamaSetup.exe" (
    start /wait "" "ollama\OllamaSetup.exe" /silent
    echo Ollama installed successfully.
) else (
    echo ERROR: OllamaSetup.exe not found.
    pause
    exit /b
)

:: 2. Setup Portable Python
echo.
echo [2/4] Extracting portable Python...
if not exist "python_env" (
    mkdir python_env
    powershell -Command "Expand-Archive -Path 'python\python-3.10.11-embed-amd64.zip' -DestinationPath 'python_env'"
)
cd python_env
:: Enable pip in embeddable python by uncommenting import site
powershell -Command "(Get-Content python310._pth) -replace '#import site', 'import site' | Set-Content python310._pth"
echo Installing python dependencies...
curl -sS https://bootstrap.pypa.io/get-pip.py -o get-pip.py
.\python.exe get-pip.py --no-warn-script-location
.\python.exe -m pip install --no-index --find-links=../wheels -r ../requirements.txt
cd ..

:: 3. Create Desktop Shortcut
echo.
echo [3/4] Creating Desktop Shortcut...
set "SHORTCUT_PATH=%USERPROFILE%\Desktop\Launch JARVIS Chat.lnk"
set "TARGET_PATH=%CD%\launch.bat"
powershell -Command "$WshShell = New-Object -ComObject WScript.Shell; $Shortcut = $WshShell.CreateShortcut('%SHORTCUT_PATH%'); $Shortcut.TargetPath = '%TARGET_PATH%'; $Shortcut.WorkingDirectory = '%CD%'; $Shortcut.Save()"

:: 4. Download Models
echo.
echo [4/4] Starting model downloads (requires internet)...
call download_models.bat

echo.
echo ====================================================
echo   Setup Completed! Double-click the desktop shortcut
echo   "Launch JARVIS Chat" to start.
echo ====================================================
pause

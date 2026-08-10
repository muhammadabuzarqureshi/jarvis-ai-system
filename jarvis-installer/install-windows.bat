@echo off
:: ============================================================
::   J.A.R.V.I.S. — Windows Installer v2.0
::   Supports: Windows 10 / 11 (64-bit)
:: ============================================================
title J.A.R.V.I.S. Installer
color 03
chcp 65001 >nul 2>&1
setlocal EnableDelayedExpansion

set "JARVIS_VERSION=2.0.0"
set "INSTALL_DIR=%USERPROFILE%\AppData\Local\JARVIS"
set "SCRIPT_DIR=%~dp0"
set "TOTAL_STEPS=7"

:: ─── Banner ───────────────────────────────────────────────
cls
echo.
echo  ██╗ █████╗ ██████╗ ██╗   ██╗██╗███████╗
echo  ██║██╔══██╗██╔══██╗██║   ██║██║██╔════╝
echo  ██║███████║██████╔╝██║   ██║██║███████╗
echo  ██║██╔══██║██╔══██╗╚██╗ ██╔╝██║╚════██║
echo  ╚█████╔╝██║  ██║██║  ██║ ╚████╔╝ ██║███████║
echo   ╚════╝ ╚═╝  ╚═╝╚═╝  ╚═╝  ╚═══╝  ╚═╝╚══════╝
echo.
echo   Just A Rather Very Intelligent System — v%JARVIS_VERSION%
echo   ═══════════════════════════════════════════════════
echo.
echo   Welcome, Sir. Installation protocol initiated.
echo   This will set up the full J.A.R.V.I.S. AI system.
echo.
pause

:: ─── Admin Check ──────────────────────────────────────────
net session >nul 2>&1
if %errorLevel% neq 0 (
  echo  [!] This installer requires Administrator privileges.
  echo  [!] Please right-click and select "Run as Administrator".
  echo.
  pause
  exit /b 1
)

:: ─── STEP 1: Node.js ──────────────────────────────────────
echo.
echo [1/%TOTAL_STEPS%] Checking Node.js...

node --version >nul 2>&1
if %errorLevel% equ 0 (
  for /f "tokens=*" %%v in ('node --version') do set NODE_VER=%%v
  echo   [OK] Node.js !NODE_VER! found.
) else (
  echo   [→] Node.js not found. Downloading installer...
  set "NODE_URL=https://nodejs.org/dist/v20.18.0/node-v20.18.0-x64.msi"
  set "NODE_MSI=%TEMP%\nodejs_installer.msi"
  powershell -Command "Invoke-WebRequest -Uri '%NODE_URL%' -OutFile '%NODE_MSI%'" >nul 2>&1
  if exist "%NODE_MSI%" (
    msiexec /i "%NODE_MSI%" /quiet /norestart ADDLOCAL=ALL
    echo   [OK] Node.js installed.
    :: Refresh PATH
    set "PATH=%PATH%;%ProgramFiles%\nodejs"
  ) else (
    echo   [!] Failed to download Node.js. Please install from https://nodejs.org
    pause
    exit /b 1
  )
)

:: ─── STEP 2: Ollama ───────────────────────────────────────
echo.
echo [2/%TOTAL_STEPS%] Checking Ollama AI Engine...

ollama --version >nul 2>&1
if %errorLevel% equ 0 (
  for /f "tokens=*" %%v in ('ollama --version 2^>^&1') do set OLLAMA_VER=%%v
  echo   [OK] Ollama found: !OLLAMA_VER!
) else (
  echo   [→] Downloading Ollama for Windows...
  set "OLLAMA_URL=https://ollama.com/download/OllamaSetup.exe"
  set "OLLAMA_EXE=%TEMP%\OllamaSetup.exe"

  :: Check if bundled installer exists first
  if exist "%SCRIPT_DIR%ollama\OllamaSetup.exe" (
    echo   [→] Using bundled Ollama installer...
    start /wait "" "%SCRIPT_DIR%ollama\OllamaSetup.exe" /S
  ) else (
    powershell -Command "Invoke-WebRequest -Uri '%OLLAMA_URL%' -OutFile '%OLLAMA_EXE%'" >nul 2>&1
    if exist "%OLLAMA_EXE%" (
      start /wait "" "%OLLAMA_EXE%" /S
    ) else (
      echo   [!] Download failed. Bundled installer not found either.
      echo   [!] Please install Ollama manually from https://ollama.com
      pause
      exit /b 1
    )
  )
  :: Refresh PATH after install
  set "PATH=%PATH%;%USERPROFILE%\AppData\Local\Programs\Ollama"
  echo   [OK] Ollama installed.
)

:: Start Ollama service
echo   [→] Starting Ollama service...
start "" /b ollama serve >nul 2>&1
timeout /t 3 /nobreak >nul
echo   [OK] Ollama service started on port 11434.

:: ─── STEP 3: Local AI Model Selection ──────────────────────
echo.
echo [3/%TOTAL_STEPS%] Local AI Model Selection...
echo.
echo   Select local AI model(s) to download:
echo     [1] qwen2.5-coder:1.5b (Fast Coding - ~1.0 GB) [Default]
echo     [2] llama3:8b (Meta General AI - ~4.7 GB)
echo     [3] deepseek-r1:14b (Reasoning & Math - ~9.0 GB)
echo     [4] qwen2.5-coder:14b (Pro Coding - ~9.0 GB)
echo     [5] gemma2:9b (Google General AI - ~5.4 GB)
echo     [6] phi4 (Microsoft Phi-4 14B - ~9.1 GB)
echo     [A] Select ALL Models
echo     [S] Skip model download
echo.
set /p MODEL_OPT=  Enter choice (e.g. 1, 2, A, S) [Default: 1]: 
if "%MODEL_OPT%"=="" set "MODEL_OPT=1"

if /i "%MODEL_OPT%"=="A" (
  echo   [→] Pulling ALL AI Models...
  ollama pull qwen2.5-coder:1.5b
  ollama pull llama3:8b
  ollama pull deepseek-r1:14b
  ollama pull qwen2.5-coder:14b
  ollama pull gemma2:9b
  ollama pull phi4
) else if /i "%MODEL_OPT%"=="S" (
  echo   [OK] Skipping model download.
) else if "%MODEL_OPT%"=="2" (
  ollama pull llama3:8b
) else if "%MODEL_OPT%"=="3" (
  ollama pull deepseek-r1:14b
) else if "%MODEL_OPT%"=="4" (
  ollama pull qwen2.5-coder:14b
) else if "%MODEL_OPT%"=="5" (
  ollama pull gemma2:9b
) else if "%MODEL_OPT%"=="6" (
  ollama pull phi4
) else (
  ollama pull qwen2.5-coder:1.5b
)
echo   [OK] AI Model download process complete.

:: ─── STEP 4: Copy Application Files ──────────────────────
echo.
echo [4/%TOTAL_STEPS%] Installing J.A.R.V.I.S. Application...

if not exist "%INSTALL_DIR%" mkdir "%INSTALL_DIR%"
if not exist "%INSTALL_DIR%\jarvis-web" mkdir "%INSTALL_DIR%\jarvis-web"

:: Copy the web app
echo   [→] Copying application files...
xcopy /E /I /Q /Y "%SCRIPT_DIR%jarvis-web" "%INSTALL_DIR%\jarvis-web\" >nul 2>&1
if %errorLevel% neq 0 (
  echo   [!] Failed to copy application files. Check permissions.
  pause
  exit /b 1
)
echo   [OK] Application files copied.

:: Install npm dependencies and build
echo   [→] Installing web dependencies (npm install)...
cd /d "%INSTALL_DIR%\jarvis-web"
call npm install --silent
if %errorLevel% neq 0 (
  echo   [!] npm install failed. Ensure Node.js is correctly installed.
  pause
  exit /b 1
)

echo   [→] Building production bundle...
call npm run build --silent
if %errorLevel% neq 0 (
  echo   [!] Build failed. Check error output above.
  pause
  exit /b 1
)
echo   [OK] Web interface built successfully.

:: ─── STEP 5: Copy Icon ────────────────────────────────────
if exist "%SCRIPT_DIR%jarvis_icon.png" (
  copy /Y "%SCRIPT_DIR%jarvis_icon.png" "%INSTALL_DIR%\jarvis_icon.png" >nul 2>&1
)

:: ─── STEP 6: Create Launch Script ────────────────────────
echo.
echo [5/%TOTAL_STEPS%] Creating Launcher...

set "LAUNCHER=%INSTALL_DIR%\launch-jarvis.bat"
(
  echo @echo off
  echo title J.A.R.V.I.S. — Starting...
  echo color 03
  echo echo  ^[J.A.R.V.I.S.^] Initializing AI Engine...
  echo.
  echo :: Start Ollama if not running
  echo tasklist /fi "IMAGENAME eq ollama.exe" ^| find /i "ollama.exe" ^>nul 2^>^&1
  echo if %%errorLevel%% neq 0 ^(
  echo   echo  ^[→^] Starting Ollama service...
  echo   start "" /b ollama serve
  echo   timeout /t 3 /nobreak ^>nul
  echo ^)
  echo.
  echo :: Serve the app
  echo echo  ^[→^] Serving J.A.R.V.I.S. on http://localhost:5173
  echo echo  ^[→^] Opening in browser...
  echo cd /d "%INSTALL_DIR%\jarvis-web"
  echo start "" "http://localhost:5173"
  echo npx --yes serve dist -l 5173 --single
) > "%LAUNCHER%"

echo   [OK] Launcher created.

:: ─── STEP 6: Desktop & Start Menu Shortcuts ──────────────
echo.
echo [6/%TOTAL_STEPS%] Creating Shortcuts...

:: Convert icon if possible (use .ico if bundled, else create basic shortcut)
set "ICON_PATH=%INSTALL_DIR%\jarvis_icon.png"
set "SHORTCUT_SCRIPT=%TEMP%\create_jarvis_shortcuts.ps1"

(
  echo $WshShell = New-Object -ComObject WScript.Shell
  echo.
  echo # Desktop shortcut
  echo $Desktop = [System.Environment]::GetFolderPath('Desktop'^)
  echo $Shortcut = $WshShell.CreateShortcut("$Desktop\J.A.R.V.I.S..lnk"^)
  echo $Shortcut.TargetPath = "%INSTALL_DIR%\launch-jarvis.bat"
  echo $Shortcut.WorkingDirectory = "%INSTALL_DIR%"
  echo $Shortcut.Description = "J.A.R.V.I.S. AI Assistant"
  echo $Shortcut.WindowStyle = 1
  echo $Shortcut.Save(^)
  echo.
  echo # Start Menu shortcut
  echo $StartMenu = [System.Environment]::GetFolderPath('StartMenu'^) + "\Programs"
  echo If (-Not ^(Test-Path "$StartMenu\JARVIS"^)^) { New-Item -Path "$StartMenu\JARVIS" -ItemType Directory ^| Out-Null }
  echo $Shortcut2 = $WshShell.CreateShortcut("$StartMenu\JARVIS\J.A.R.V.I.S..lnk"^)
  echo $Shortcut2.TargetPath = "%INSTALL_DIR%\launch-jarvis.bat"
  echo $Shortcut2.WorkingDirectory = "%INSTALL_DIR%"
  echo $Shortcut2.Description = "J.A.R.V.I.S. AI Assistant"
  echo $Shortcut2.Save(^)
  echo.
  echo Write-Host "  [OK] Shortcuts created on Desktop and Start Menu."
) > "%SHORTCUT_SCRIPT%"

powershell -ExecutionPolicy Bypass -File "%SHORTCUT_SCRIPT%"

:: Add to Windows PATH
echo   [→] Adding 'jarvis' to system PATH...
setx PATH "%PATH%;%INSTALL_DIR%" /M >nul 2>&1

:: Create a jarvis.bat wrapper in INSTALL_DIR for "jarvis" command
(
  echo @echo off
  echo call "%INSTALL_DIR%\launch-jarvis.bat"
) > "%INSTALL_DIR%\jarvis.bat"
echo   [OK] You can now type 'jarvis' in any Command Prompt.

:: ─── STEP 7: Add Uninstaller ──────────────────────────────
echo.
echo [7/%TOTAL_STEPS%] Creating Uninstaller...

set "UNINSTALLER=%INSTALL_DIR%\uninstall-jarvis.bat"
(
  echo @echo off
  echo title J.A.R.V.I.S. Uninstaller
  echo echo Uninstalling J.A.R.V.I.S....
  echo taskkill /f /im ollama.exe ^>nul 2^>^&1
  echo timeout /t 2 /nobreak ^>nul
  echo rmdir /S /Q "%INSTALL_DIR%"
  echo del /Q "%USERPROFILE%\Desktop\J.A.R.V.I.S..lnk" ^>nul 2^>^&1
  echo echo J.A.R.V.I.S. has been uninstalled.
  echo pause
) > "%UNINSTALLER%"
echo   [OK] Uninstaller created at %UNINSTALLER%

:: Register in Windows Add/Remove Programs
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\JARVIS" /v "DisplayName" /t REG_SZ /d "J.A.R.V.I.S. AI Assistant" /f >nul 2>&1
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\JARVIS" /v "DisplayVersion" /t REG_SZ /d "%JARVIS_VERSION%" /f >nul 2>&1
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\JARVIS" /v "Publisher" /t REG_SZ /d "J.A.R.V.I.S. Project" /f >nul 2>&1
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\JARVIS" /v "UninstallString" /t REG_SZ /d "%UNINSTALLER%" /f >nul 2>&1
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\JARVIS" /v "InstallLocation" /t REG_SZ /d "%INSTALL_DIR%" /f >nul 2>&1
echo   [OK] Registered in Windows Apps & Features.

:: ─── Done! ────────────────────────────────────────────────
echo.
echo  ═══════════════════════════════════════════════════════
echo   J.A.R.V.I.S. INSTALLATION COMPLETE — ONLINE, SIR.
echo  ═══════════════════════════════════════════════════════
echo.
echo   [START] Double-click "J.A.R.V.I.S." on your Desktop
echo   [START] Or search "JARVIS" in the Start Menu
echo   [START] Or type: jarvis  (in any Command Prompt)
echo   [OPEN ] Browser will auto-open: http://localhost:5173
echo.
echo   To add more AI models: ollama pull ^<model-name^>
echo   To uninstall: Run %INSTALL_DIR%\uninstall-jarvis.bat
echo.
pause

:: Auto-launch on first install
set /p LAUNCH=   Launch J.A.R.V.I.S. now? [Y/N]: 
if /i "%LAUNCH%"=="Y" (
  start "" "%INSTALL_DIR%\launch-jarvis.bat"
)
endlocal

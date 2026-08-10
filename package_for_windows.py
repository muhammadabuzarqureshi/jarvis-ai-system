import os
import shutil
import urllib.request
import subprocess
import sys

# Paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PACK_DIR = os.path.join(BASE_DIR, "jarvis_windows_package")
APP_DIR = os.path.join(PACK_DIR, "app")
OLLAMA_DIR = os.path.join(PACK_DIR, "ollama")
PYTHON_DIR = os.path.join(PACK_DIR, "python")
WHEELS_DIR = os.path.join(PACK_DIR, "wheels")
MODELS_DIR = os.path.join(PACK_DIR, "models")

SOURCE_MODELS = os.path.expanduser("~/.ollama/models")

print("==================================================")
# Create directories
print("Creating directory structure...")
for d in [PACK_DIR, APP_DIR, OLLAMA_DIR, PYTHON_DIR, WHEELS_DIR, MODELS_DIR]:
    os.makedirs(d, exist_ok=True)

# 1. Copy Application Files
print("Copying application files...")
app_files = ["jarvis_chat.py", "jarvis_agency.py", "jarvis_memory.py", "jarvis.py", "jarvis_config.json"]
for f in app_files:
    src = os.path.join(BASE_DIR, f)
    if os.path.exists(src):
        shutil.copy2(src, os.path.join(APP_DIR, f))
        print(f"  * Copied {f}")

# Write requirements.txt
requirements_content = """requests
psutil
SpeechRecognition
pyaudio
"""
with open(os.path.join(PACK_DIR, "requirements.txt"), "w") as f:
    f.write(requirements_content)
print("  * Created requirements.txt")

# 2. Download Windows Ollama Installer
ollama_url = "https://ollama.com/download/OllamaSetup.exe"
ollama_dest = os.path.join(OLLAMA_DIR, "OllamaSetup.exe")
print(f"Downloading Ollama Windows Installer from {ollama_url}...")
try:
    urllib.request.urlretrieve(ollama_url, ollama_dest)
    print("  * Downloaded OllamaSetup.exe successfully.")
except Exception as e:
    print(f"  * Failed to download Ollama: {e}")

# 3. Download Embeddable Python for Windows
python_url = "https://www.python.org/ftp/python/3.10.11/python-3.10.11-embed-amd64.zip"
python_dest = os.path.join(PYTHON_DIR, "python-3.10.11-embed-amd64.zip")
print(f"Downloading Embeddable Windows Python from {python_url}...")
try:
    urllib.request.urlretrieve(python_url, python_dest)
    print("  * Downloaded Embeddable Python successfully.")
except Exception as e:
    print(f"  * Failed to download Python: {e}")

# 4. Download Windows-compatible Wheels
print("Downloading Windows wheel files for dependencies...")
pip_cmd = [
    sys.executable, "-m", "pip", "download",
    "-d", WHEELS_DIR,
    "--only-binary=:all:",
    "--platform", "win_amd64",
    "--python-version", "3.10",
    "--implementation", "cp",
    "--abi", "cp310",
    "requests", "psutil", "SpeechRecognition", "pyaudio"
]
try:
    subprocess.run(pip_cmd, check=True)
    print("  * Windows wheels downloaded successfully.")
except Exception as e:
    print(f"  * Failed to download wheels: {e}")

# 5. Write Batch Files
print("Creating batch scripts...")

install_bat = """@echo off
title JARVIS Offline Setup
echo ====================================================
echo      J.A.R.V.I.S. Windows Offline Installer
echo ====================================================
echo.

:: 1. Install Ollama
echo [1/4] Installing Ollama for Windows...
if exist "ollama\\OllamaSetup.exe" (
    start /wait "" "ollama\\OllamaSetup.exe" /silent
    echo Ollama installed successfully.
) else (
    echo ERROR: OllamaSetup.exe not found.
    pause
    exit /b
)

:: 2. Copy Models
echo.
echo [2/4] Copying offline models to Ollama directory...
set "OLLAMA_MODELS_DIR=%USERPROFILE%\\.ollama\\models"
if not exist "%OLLAMA_MODELS_DIR%" mkdir "%OLLAMA_MODELS_DIR%"
echo Copying models (this may take a few minutes for 35 GB of files)...
xcopy /E /I /Y "models\\*" "%OLLAMA_MODELS_DIR%\\"
echo Models copied successfully.

:: 3. Setup Portable Python
echo.
echo [3/4] Extracting portable Python...
if not exist "python_env" (
    mkdir python_env
    powershell -Command "Expand-Archive -Path 'python\\python-3.10.11-embed-amd64.zip' -DestinationPath 'python_env'"
)
cd python_env
:: Enable pip in embeddable python by uncommenting import site
powershell -Command "(Get-Content python310._pth) -replace '#import site', 'import site' | Set-Content python310._pth"
echo Installing python dependencies...
curl -sS https://bootstrap.pypa.io/get-pip.py -o get-pip.py
.\\python.exe get-pip.py --no-warn-script-location
.\\python.exe -m pip install --no-index --find-links=../wheels -r ../requirements.txt
cd ..

:: 4. Create Desktop Shortcut
echo.
echo [4/4] Creating Desktop Shortcut...
set "SHORTCUT_PATH=%USERPROFILE%\\Desktop\\Launch JARVIS Chat.lnk"
set "TARGET_PATH=%CD%\\launch.bat"
powershell -Command "$WshShell = New-Object -ComObject WScript.Shell; $Shortcut = $WshShell.CreateShortcut('%SHORTCUT_PATH%'); $Shortcut.TargetPath = '%TARGET_PATH%'; $Shortcut.WorkingDirectory = '%CD%'; $Shortcut.Save()"

echo.
echo ====================================================
echo   J.A.R.V.I.S. Setup Completed Successfully!
echo   Double-click the "Launch JARVIS Chat" icon on
echo   your Desktop to start.
echo ====================================================
pause
"""

launch_bat = """@echo off
title Launching JARVIS Chat...
cd /d "%~dp0"

:: Start Ollama if not running
tasklist | findstr /i "ollama.exe" >nul
if errorlevel 1 (
    echo Starting Ollama server...
    start "" "%USERPROFILE%\\AppData\\Local\\Programs\\Ollama\\ollama.exe" serve
    timeout /t 5 >nul
)

:: Launch Chat app using portable Python
"%CD%\\python_env\\python.exe" "%CD%\\app\\jarvis_chat.py"
pause
"""

with open(os.path.join(PACK_DIR, "install.bat"), "w", newline="\r\n") as f:
    f.write(install_bat)
print("  * Created install.bat")

with open(os.path.join(PACK_DIR, "launch.bat"), "w", newline="\r\n") as f:
    f.write(launch_bat)
print("  * Created launch.bat")

# 6. Copy Model Blobs
print("Copying local models (this will take a while, please wait)...")
if os.path.exists(SOURCE_MODELS):
    try:
        # Copy manifests
        src_manifests = os.path.join(SOURCE_MODELS, "manifests")
        dest_manifests = os.path.join(MODELS_DIR, "manifests")
        if os.path.exists(src_manifests):
            shutil.copytree(src_manifests, dest_manifests, dirs_exist_ok=True)
            print("  * Copied manifests")
            
        # Copy blobs
        src_blobs = os.path.join(SOURCE_MODELS, "blobs")
        dest_blobs = os.path.join(MODELS_DIR, "blobs")
        if os.path.exists(src_blobs):
            shutil.copytree(src_blobs, dest_blobs, dirs_exist_ok=True)
            print("  * Copied blobs")
            
        print("  * Models copied successfully.")
    except Exception as e:
        print(f"  * Failed to copy models: {e}")
else:
    print(f"  * WARNING: Source models folder {SOURCE_MODELS} not found.")

print("\n==================================================")
print("J.A.R.V.I.S. Windows Package assembled successfully!")
print(f"Package location: {PACK_DIR}")
print("==================================================")

<#
  J.A.R.V.I.S. installer for Windows 10 and 11 (64-bit)

  install-windows.bat                     asks what to install
  install-windows.bat -Yes                installs without questions
    -Models "llama3:8b phi4"              models to download, or: all, none
    -NoOllama                             do not install or start Ollama
  install-windows.bat -Uninstall

  Everything goes into %LOCALAPPDATA%\JARVIS. No administrator rights,
  and only your own PATH gets one extra entry.
#>
param(
  [switch]$Yes,
  [string]$Models = '',
  [switch]$NoOllama,
  [switch]$Uninstall
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'   # downloads are many times faster without the bar
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

$Version = '2.1.0'
$Dir = Join-Path $env:LOCALAPPDATA 'JARVIS'
$Src = $PSScriptRoot
$Root = $Src
if (-not (Test-Path "$Root\jarvis-web")) { $Root = Split-Path $Src }
$NodeMin = 22
$DefaultModel = 'qwen2.5-coder:1.5b'
$RegKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\JARVIS'
$DesktopLink = Join-Path ([Environment]::GetFolderPath('Desktop')) 'JARVIS.lnk'
$MenuLink = Join-Path ([Environment]::GetFolderPath('Programs')) 'JARVIS.lnk'

function Step($n, $text) { Write-Host "`n[$n/6] $text" -ForegroundColor Cyan }
function Ok($text) { Write-Host "  OK  $text" -ForegroundColor Green }
function Info($text) { Write-Host "      $text" }
function Warn($text) { Write-Host "  !   $text" -ForegroundColor Yellow }
function Find-App($name) { (Get-Command $name -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1).Source }

# Runs a program. PowerShell 5.1 would treat normal messages on stderr as errors.
function Invoke-App([string]$File, [string[]]$Arguments) {
  $ErrorActionPreference = 'Continue'
  & $File @Arguments 2>&1 | ForEach-Object { Info "$_" }
}

# Changes only the PATH of this user, and keeps entries such as %USERPROFILE% as they are.
function Set-UserPath([bool]$Add) {
  $key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Environment', $true)
  $old = [string]$key.GetValue('Path', '', 'DoNotExpandEnvironmentNames')
  $entries = @($old -split ';' | Where-Object { $_ -and $_.TrimEnd('\') -ne $Dir })
  if ($Add) { $entries += $Dir }
  $new = $entries -join ';'
  if ($new -ne $old) {
    $key.SetValue('Path', $new, 'ExpandString')
    # Setting and removing a variable tells open programs that the environment changed.
    [Environment]::SetEnvironmentVariable('JARVIS_REFRESH', '1', 'User')
    [Environment]::SetEnvironmentVariable('JARVIS_REFRESH', $null, 'User')
  }
  $key.Close()
}

function Remove-Jarvis {
  foreach ($item in 'jarvis-web', 'app', 'venv', 'node') {
    if (Test-Path "$Dir\$item") { Remove-Item "$Dir\$item" -Recurse -Force }
  }
  foreach ($file in "$Dir\jarvis.bat", "$Dir\jarvis_icon.ico", "$Dir\uninstall.ps1", $DesktopLink, $MenuLink) {
    if (Test-Path $file) { Remove-Item $file -Force }
  }
  if ((Test-Path $Dir) -and -not (Get-ChildItem $Dir -Force)) { Remove-Item $Dir }
  Set-UserPath $false
  if (Test-Path $RegKey) { Remove-Item $RegKey -Recurse -Force }
  Write-Host 'J.A.R.V.I.S. is removed. Ollama and its models are not touched.'
  Write-Host "Your settings are still in $env:USERPROFILE\.jarvis."
}

function Find-Node {
  foreach ($path in (Find-App 'node.exe'), "$Dir\node\node.exe") {
    if ($path -and (Test-Path $path)) {
      $major = & $path -p "process.versions.node.split('.')[0]"
      if ([int]$major -ge $NodeMin) { return $path }
    }
  }
}

function Install-Node {
  $arch = if ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64') { 'arm64' } else { 'x64' }
  $base = 'https://nodejs.org/dist/latest-v24.x'
  $sums = (Invoke-WebRequest "$base/SHASUMS256.txt" -UseBasicParsing).Content
  if ($sums -is [byte[]]) { $sums = [Text.Encoding]::UTF8.GetString($sums) }
  if ($sums -notmatch "(?m)^([0-9a-f]{64})\s+(node-v[\d.]+-win-$arch\.zip)") { throw 'Could not find the Node.js download.' }
  $hash = $Matches[1]
  $file = $Matches[2]
  Info "Downloading $file (only for J.A.R.V.I.S.)..."
  $zip = Join-Path $env:TEMP $file
  Invoke-WebRequest "$base/$file" -OutFile $zip -UseBasicParsing
  if ((Get-FileHash $zip -Algorithm SHA256).Hash -ne $hash) {
    Remove-Item $zip
    throw 'The Node.js download is damaged. Please try again.'
  }
  if (Test-Path "$Dir\node") { Remove-Item "$Dir\node" -Recurse -Force }
  # Unpacked next to its final place, because Windows limits the length of paths.
  $unpacked = "$Dir\n"
  if (Test-Path $unpacked) { Remove-Item $unpacked -Recurse -Force }
  Expand-Archive $zip $unpacked
  Move-Item (Get-ChildItem $unpacked | Select-Object -First 1).FullName "$Dir\node"
  Remove-Item $unpacked, $zip -Recurse -Force
  return "$Dir\node\node.exe"
}

function Find-Ollama {
  $found = Find-App 'ollama.exe'
  if ($found) { return $found }
  $default = "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe"
  if (Test-Path $default) { return $default }
}

function Test-Ollama {
  try { Invoke-WebRequest 'http://127.0.0.1:11434' -UseBasicParsing -TimeoutSec 5 | Out-Null; return $true } catch { return $false }
}

function Install-Ollama {
  Info 'Downloading Ollama (more than 1 GB)...'
  $setup = Join-Path $env:TEMP 'OllamaSetup.exe'
  Invoke-WebRequest 'https://ollama.com/download/OllamaSetup.exe' -OutFile $setup -UseBasicParsing
  $signature = Get-AuthenticodeSignature $setup
  if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'Ollama') {
    Remove-Item $setup
    throw 'The Ollama download is not signed by Ollama. It was deleted.'
  }
  # Not -Wait: the setup opens the Ollama app, and -Wait would wait until that app is closed too.
  $process = Start-Process $setup -ArgumentList '/VERYSILENT', '/NORESTART' -PassThru
  $null = $process.Handle  # needed, or ExitCode stays empty
  $process.WaitForExit()
  if ($process.ExitCode -ne 0) { throw "The Ollama setup failed (code $($process.ExitCode)). Please install it from https://ollama.com and try again." }
  Remove-Item $setup -ErrorAction SilentlyContinue
}

function Select-Models {
  $list = @(Get-Content "$Src\models.txt" | Where-Object { $_ } | ForEach-Object {
      $name, $text, $size = $_ -split '\|'
      [pscustomobject]@{ Name = $name; Text = $text; Size = $size }
    })
  $choice = $Models.Trim()
  if (-not $choice -and -not $Yes) {
    for ($i = 0; $i -lt $list.Count; $i++) {
      Write-Host ('   [{0}] {1,-20} {2}, {3}' -f ($i + 1), $list[$i].Name, $list[$i].Text, $list[$i].Size)
    }
    Write-Host '   [A] all   [S] skip   or type the name of any Ollama model'
    $choice = (Read-Host "  Your choice, for example '1 3' (Enter for 1)").Trim()
  }
  if (-not $choice) { $choice = $DefaultModel }
  if ($choice -in 'a', 'all') { return $list.Name }
  if ($choice -in 's', 'none') { return }
  foreach ($item in $choice -split '[\s,]+' | Where-Object { $_ }) {
    if ($item -match '^\d$') {
      if ([int]$item -lt 1 -or [int]$item -gt $list.Count) { throw "There is no model number $item." }
      $list[[int]$item - 1].Name
    } else {
      $item
    }
  }
}

function Find-Python {
  $ErrorActionPreference = 'Continue'
  foreach ($name in 'py.exe', 'python.exe', 'python3.exe') {
    $path = Find-App $name
    if (-not $path) { continue }
    $more = @(if ($name -eq 'py.exe') { '-3' })
    # The Microsoft Store placeholder has the same name but is not Python.
    $exe = & $path @more -c 'import sys; sys.version_info >= (3, 10) and print(sys.executable)' 2>$null
    if ($LASTEXITCODE -eq 0 -and $exe) { return "$exe" }
  }
}

function New-Shortcut($path) {
  $link = (New-Object -ComObject WScript.Shell).CreateShortcut($path)
  $link.TargetPath = "$Dir\jarvis.bat"
  $link.WorkingDirectory = $Dir
  $link.Description = 'J.A.R.V.I.S. personal AI assistant'
  if (Test-Path "$Dir\jarvis_icon.ico") { $link.IconLocation = "$Dir\jarvis_icon.ico" }
  $link.Save()
}

function Build-WebApp($web, $node) {
  Info 'Building the web app...'
  $build = Join-Path $env:TEMP ('jarvis-build-' + [guid]::NewGuid())
  New-Item $build -ItemType Directory | Out-Null
  Get-ChildItem $web -Force | Where-Object { $_.Name -notin 'node_modules', 'dist' } | Copy-Item -Destination $build -Recurse
  $npm = Join-Path (Split-Path $node) 'npm.cmd'
  if (-not (Test-Path $npm)) { $npm = Find-App 'npm.cmd' }
  Push-Location $build
  try {
    Invoke-App $npm @('ci', '--silent', '--no-audit', '--no-fund')
    if ($LASTEXITCODE -ne 0) { throw 'npm could not download the packages. Please check the internet connection.' }
    Invoke-App $npm @('run', 'build', '--silent')
    if ($LASTEXITCODE -ne 0) { throw 'The web app could not be built.' }
  } finally {
    Pop-Location
  }
  return $build
}

function Install-Jarvis {
  Write-Host "`n  J.A.R.V.I.S. installer`n  Installs into $Dir"
  if (-not $Yes) { Read-Host '  Press Enter to start, or Ctrl+C to stop' | Out-Null }
  New-Item $Dir -ItemType Directory -Force | Out-Null

  Step 1 'Node.js'
  $node = Find-Node
  if (-not $node) { $node = Install-Node }
  $env:PATH = "$(Split-Path $node);$env:PATH"
  Ok "Node.js $(& $node --version)"

  Step 2 'Ollama AI engine'
  $ollama = $null
  if ($NoOllama) {
    Info 'Skipped.'
  } else {
    $ollama = Find-Ollama
    if (-not $ollama) {
      Install-Ollama
      $ollama = Find-Ollama
    }
    if (-not $ollama) { throw 'Ollama is not installed. Please install it from https://ollama.com and try again.' }
    if (-not (Test-Ollama)) {
      Info 'Starting Ollama...'
      Start-Process $ollama -ArgumentList 'serve' -WindowStyle Hidden
      for ($i = 0; $i -lt 20 -and -not (Test-Ollama); $i++) { Start-Sleep 1 }
    }
    if (-not (Test-Ollama)) { throw 'Ollama does not start. Open the Ollama app once and try again.' }
    Ok 'Ollama is running'
  }

  Step 3 'AI models'
  $chosen = @(if ($ollama) { Select-Models })
  if (-not $chosen) { Info 'No download.' }
  foreach ($model in $chosen) {
    Info "Downloading $model..."
    if ($Yes) { Invoke-App $ollama @('pull', $model) } else { & $ollama pull $model }
    if ($LASTEXITCODE -eq 0) { Ok $model } else { Warn "Could not download $model. Try later: ollama pull $model" }
  }

  Step 4 'Web app'
  $web = "$Root\jarvis-web"
  if (-not (Test-Path "$web\server.mjs")) { throw 'The folder jarvis-web is missing next to this installer.' }
  $build = $web
  if (-not (Test-Path "$web\dist\index.html")) { $build = Build-WebApp $web $node | Select-Object -Last 1 }
  if (Test-Path "$Dir\jarvis-web") { Remove-Item "$Dir\jarvis-web" -Recurse -Force }
  New-Item "$Dir\jarvis-web" -ItemType Directory | Out-Null
  Copy-Item "$build\dist", "$build\server.mjs" "$Dir\jarvis-web" -Recurse
  if ($build -ne $web) { Remove-Item $build -Recurse -Force }
  Ok 'Installed'

  Step 5 'Terminal chat (Python)'
  $python = Find-Python
  if (-not $python) {
    Warn 'Skipped: needs Python 3.10 or newer. The web app works without it.'
  } else {
    foreach ($item in 'app', 'venv') {
      if (Test-Path "$Dir\$item") { Remove-Item "$Dir\$item" -Recurse -Force }
    }
    New-Item "$Dir\app" -ItemType Directory | Out-Null
    Copy-Item "$Root\jarvis*.py", "$Root\requirements*.txt" "$Dir\app"
    Invoke-App $python @('-m', 'venv', "$Dir\venv")
    $packages = @('-m', 'pip', 'install', '--quiet', '--disable-pip-version-check', '-r', "$Dir\app\requirements.txt")
    Invoke-App "$Dir\venv\Scripts\python.exe" $packages
    if ($LASTEXITCODE -eq 0) {
      Ok 'Installed'
    } else {
      Remove-Item "$Dir\venv" -Recurse -Force
      Warn 'Skipped: the Python packages could not be downloaded.'
    }
  }

  Step 6 'Start command and shortcuts'
  # %~dp0 is the folder of the file itself, so special letters in user names are no problem.
  @'
@echo off
rem Starts the J.A.R.V.I.S. web app. "jarvis chat" starts the terminal chat.
setlocal
title J.A.R.V.I.S.
set "PATH=%PATH%;%~dp0node;%LOCALAPPDATA%\Programs\Ollama"
curl -fs http://127.0.0.1:11434 >nul 2>&1
if errorlevel 1 (
  where ollama >nul 2>&1 && start "Ollama" /min ollama serve
)
if /i "%~1"=="chat" goto chat
if "%~1"=="" (node "%~dp0jarvis-web\server.mjs" --open) else (node "%~dp0jarvis-web\server.mjs" %*)
if errorlevel 1 pause
exit /b
:chat
if not exist "%~dp0venv\Scripts\python.exe" (
  echo The terminal chat is not installed. It needs Python 3.10 or newer.
  exit /b 1
)
"%~dp0venv\Scripts\python.exe" "%~dp0app\jarvis_chat.py" %2 %3
'@ | Set-Content "$Dir\jarvis.bat" -Encoding Ascii
  foreach ($icon in "$Src\jarvis_icon.ico", "$Root\jarvis_icon.ico") {
    if (Test-Path $icon) {
      Copy-Item $icon $Dir
      break
    }
  }
  Copy-Item "$Src\install-windows.ps1" "$Dir\uninstall.ps1"
  New-Shortcut $DesktopLink
  New-Shortcut $MenuLink
  Set-UserPath $true

  New-Item $RegKey -Force | Out-Null
  $values = @{
    DisplayName     = 'J.A.R.V.I.S. AI Assistant'
    DisplayVersion  = $Version
    Publisher       = 'Muhammad Abuzar Qureshi'
    InstallLocation = $Dir
    DisplayIcon     = "$Dir\jarvis_icon.ico"
    UninstallString = "powershell -NoProfile -ExecutionPolicy Bypass -File `"$Dir\uninstall.ps1`" -Uninstall"
  }
  foreach ($name in $values.Keys) { Set-ItemProperty $RegKey $name $values[$name] }
  foreach ($name in 'NoModify', 'NoRepair') { Set-ItemProperty $RegKey $name 1 -Type DWord }
  Ok 'Desktop, Start menu and the command "jarvis" (in new windows)'

  Write-Host "`n  J.A.R.V.I.S. is ready, Sir." -ForegroundColor Cyan
  Write-Host '    Web app:        jarvis          (http://localhost:5173)'
  if (Test-Path "$Dir\venv") { Write-Host '    Terminal chat:  jarvis chat' }
  Write-Host '    Remove:         Windows Settings > Apps > J.A.R.V.I.S.'
  if (-not $Yes -and (Read-Host '  Start it now? (y/n)') -eq 'y') { Start-Process "$Dir\jarvis.bat" }
}

try {
  if ($Uninstall) { Remove-Jarvis } else { Install-Jarvis }
} catch {
  Write-Host "`n  X   $($_.Exception.Message)" -ForegroundColor Red
  exit 1
}
exit 0

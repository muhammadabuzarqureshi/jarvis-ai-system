#!/usr/bin/env bash
# ============================================================
#   J.A.R.V.I.S. installer for Linux and macOS
#
#   bash install.sh                     asks what to install
#   bash install.sh --yes               installs without questions
#     --models "llama3:8b phi4"         models to download, or: all, none
#     --no-ollama                       do not install or start Ollama
#   bash install.sh --uninstall
#
#   Everything goes into ~/.jarvis. Only installing Ollama on
#   Linux asks for your password.
# ============================================================
set -euo pipefail   # this file must also work with the old Bash 3.2 of macOS

DIR="$HOME/.jarvis"
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$SRC"
[ -d "$ROOT/jarvis-web" ] || ROOT="$(dirname "$SRC")"
BIN="$HOME/.local/bin"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
MAC_APP="$HOME/Applications/JARVIS.app"
NODE_MIN=22
DEFAULT_MODEL="qwen2.5-coder:1.5b"

ASK=true
OLLAMA=true
MODELS=""
UNINSTALL=false
while [ $# -gt 0 ]; do
  case "$1" in
    --yes) ASK=false ;;
    --models) MODELS="${2:?--models needs a value}"; shift ;;
    --no-ollama) OLLAMA=false ;;
    --uninstall) UNINSTALL=true ;;
    -h|--help) sed -n '2,15p' "$0"; exit 0 ;;
    *) echo "Unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done

if [ -t 1 ]; then C='\033[0;36m'; G='\033[0;32m'; Y='\033[1;33m'; R='\033[0;31m'; N='\033[0m'
else C=''; G=''; Y=''; R=''; N=''; fi
step() { printf "\n${C}[%s/6]${N} %s\n" "$1" "$2"; }
ok()   { printf "  ${G}OK${N}  %s\n" "$1"; }
info() { printf "      %s\n" "$1"; }
warn() { printf "  ${Y}!${N}   %s\n" "$1"; }
fail() { printf "  ${R}X   %s${N}\n" "$1" >&2; exit 1; }
have() { command -v "$1" >/dev/null 2>&1; }

if $UNINSTALL; then
  # Settings and memory stay, because they belong to the user.
  rm -rf "$DIR/jarvis-web" "$DIR/app" "$DIR/venv" "$DIR/node" "$DIR/logs" "$MAC_APP"
  rm -f "$DIR/start-jarvis.sh" "$DIR/jarvis_icon.png" "$APPS/jarvis.desktop"
  if [ -L "$BIN/jarvis" ]; then rm -f "$BIN/jarvis"; fi
  echo "J.A.R.V.I.S. is removed. Your settings are still in $DIR."
  echo "Ollama and its models are not touched."
  exit 0
fi

case "$(uname -s)" in
  Darwin) OS=macos; NODE_OS=darwin ;;
  Linux)  OS=linux; NODE_OS=linux ;;
  *) fail "This installer is for Linux and macOS. On Windows, use install-windows.bat." ;;
esac

echo ""
echo "  J.A.R.V.I.S. installer"
echo "  Installs into $DIR"
if $ASK; then read -rp "  Press Enter to start, or Ctrl+C to stop: " _; fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# ── 1. Node.js ──────────────────────────────────────────────
step 1 "Node.js"
have curl || fail "Please install curl first."

NODE=""
for candidate in "$(command -v node || true)" "$DIR/node/bin/node"; do
  if [ -x "$candidate" ]; then
    major="$("$candidate" -p 'process.versions.node.split(".")[0]' 2>/dev/null || echo 0)"
    if [ "$major" -ge "$NODE_MIN" ]; then NODE="$candidate"; break; fi
  fi
done
if [ -z "$NODE" ]; then
  case "$(uname -m)" in
    x86_64|amd64) arch=x64 ;;
    arm64|aarch64) arch=arm64 ;;
    *) fail "Please install Node.js $NODE_MIN or newer from https://nodejs.org" ;;
  esac
  base="https://nodejs.org/dist/latest-v24.x"
  curl -fsSL "$base/SHASUMS256.txt" -o "$TMP/sums"
  line="$(grep "node-v[0-9.]*-$NODE_OS-$arch\.tar\.gz\$" "$TMP/sums")"
  file="${line##* }"
  info "Downloading $file (only for J.A.R.V.I.S.)..."
  curl -fsSL "$base/$file" -o "$TMP/$file"
  if have sha256sum; then sum="$(sha256sum "$TMP/$file")"; else sum="$(shasum -a 256 "$TMP/$file")"; fi
  [ "${sum%% *}" = "${line%% *}" ] || fail "The Node.js download is damaged. Please try again."
  rm -rf "$DIR/node"
  mkdir -p "$DIR/node"
  tar -xzf "$TMP/$file" -C "$DIR/node" --strip-components=1
  NODE="$DIR/node/bin/node"
fi
NODE_DIR="$(cd "$(dirname "$NODE")" && pwd)"
export PATH="$NODE_DIR:$PATH"
ok "Node.js $("$NODE" --version)"

# ── 2. Ollama ───────────────────────────────────────────────
step 2 "Ollama AI engine"
ollama_runs() { curl -fs http://127.0.0.1:11434 >/dev/null 2>&1; }

if ! $OLLAMA; then
  info "Skipped."
else
  if have ollama; then
    ok "Ollama is already installed"
  elif [ "$OS" = macos ]; then
    info "Downloading Ollama..."
    curl -fsSL "https://ollama.com/download/Ollama-darwin.zip" -o "$TMP/ollama.zip"
    ditto -xk "$TMP/ollama.zip" "$TMP"
    codesign --verify --deep "$TMP/Ollama.app" || fail "The Ollama download is damaged. Please try again."
    mkdir -p "$HOME/Applications" "$BIN"
    rm -rf "$HOME/Applications/Ollama.app"
    mv "$TMP/Ollama.app" "$HOME/Applications/"
    ln -sf "$HOME/Applications/Ollama.app/Contents/Resources/ollama" "$BIN/ollama"
    export PATH="$BIN:$PATH"
    ok "Ollama installed in ~/Applications"
  else
    # Ollama's own installer needs sudo.
    if [ ! -t 0 ] && ! sudo -n true 2>/dev/null; then
      fail "Installing Ollama needs your password. Run 'bash install.sh' in a terminal, or install it from https://ollama.com first."
    fi
    info "Running Ollama's installer (it can ask for your password)..."
    curl -fsSL https://ollama.com/install.sh | sh
    ok "Ollama installed"
  fi

  if ! ollama_runs; then
    info "Starting Ollama..."
    mkdir -p "$DIR/logs"
    nohup ollama serve >"$DIR/logs/ollama.log" 2>&1 &
    for _ in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do
      if ollama_runs; then break; fi
      sleep 1
    done
  fi
  ollama_runs || fail "Ollama does not start. See $DIR/logs/ollama.log"
  ok "Ollama is running"
fi

# ── 3. AI models ────────────────────────────────────────────
step 3 "AI models"
SHOW=false
if $OLLAMA && $ASK && [ -z "$MODELS" ]; then SHOW=true; fi
names=()
while IFS='|' read -r name text size; do
  if [ -z "$name" ]; then continue; fi
  names+=("$name")
  if $SHOW; then printf "   [%s] %-20s %s, %s\n" "${#names[@]}" "$name" "$text" "$size"; fi
done < "$SRC/models.txt"
if $SHOW; then
  echo "   [A] all   [S] skip   or type the name of any Ollama model"
  read -rp "  Your choice, for example '1 3' (Enter for 1): " MODELS
fi
if ! $OLLAMA; then MODELS=none; fi

chosen=()
case "${MODELS:-$DEFAULT_MODEL}" in
  a|A|all) chosen=("${names[@]}") ;;
  s|S|none) ;;
  *)
    for item in $(printf '%s' "${MODELS:-$DEFAULT_MODEL}" | tr ',' ' '); do
      case "$item" in
        [0-9])
          if [ "$item" -lt 1 ] || [ "$item" -gt "${#names[@]}" ]; then fail "There is no model number $item."; fi
          chosen+=("${names[$((item - 1))]}") ;;
        *) chosen+=("$item") ;;
      esac
    done ;;
esac
if [ "${#chosen[@]}" -eq 0 ]; then
  info "No download."
else
  for model in "${chosen[@]}"; do
    info "Downloading $model..."
    if ollama pull "$model"; then ok "$model"
    else warn "Could not download $model. Try later: ollama pull $model"; fi
  done
fi

# ── 4. Web app ──────────────────────────────────────────────
step 4 "Web app"
WEB="$ROOT/jarvis-web"
[ -f "$WEB/server.mjs" ] || fail "The folder jarvis-web is missing next to this installer."
if [ ! -f "$WEB/dist/index.html" ]; then
  info "Building the web app..."
  mkdir "$TMP/web"
  for item in "$WEB"/*; do
    case "$(basename "$item")" in
      node_modules|dist) ;;
      *) cp -R "$item" "$TMP/web/" ;;
    esac
  done
  WEB="$TMP/web"
  (cd "$WEB" && npm ci --silent --no-audit --no-fund && npm run build --silent) \
    || fail "The web app could not be built. Please check the internet connection."
fi
rm -rf "$DIR/jarvis-web"
mkdir -p "$DIR/jarvis-web"
cp -R "$WEB/dist" "$WEB/server.mjs" "$DIR/jarvis-web/"
ok "Installed"

# ── 5. Terminal chat ────────────────────────────────────────
step 5 "Terminal chat (Python)"
PYTHON=""
for candidate in python3 python3.14 python3.13 python3.12 python3.11 python3.10; do
  if have "$candidate" && "$candidate" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
    PYTHON="$candidate"; break
  fi
done
if [ -z "$PYTHON" ]; then
  warn "Skipped: needs Python 3.10 or newer. The web app works without it."
else
  rm -rf "$DIR/app" "$DIR/venv"
  mkdir -p "$DIR/app"
  cp "$ROOT"/jarvis*.py "$ROOT"/requirements*.txt "$DIR/app/"
  if "$PYTHON" -m venv "$DIR/venv" >/dev/null 2>&1 \
     && "$DIR/venv/bin/python" -m pip install --quiet --disable-pip-version-check -r "$DIR/app/requirements.txt"; then
    ok "Installed"
  else
    rm -rf "$DIR/venv" "$DIR/app"
    warn "Skipped: could not prepare Python. On Debian and Ubuntu: sudo apt install python3-venv"
  fi
fi

# ── 6. Start command and shortcut ───────────────────────────
step 6 "Start command and shortcut"
cat > "$DIR/start-jarvis.sh" <<LAUNCHER
#!/usr/bin/env bash
# Starts the J.A.R.V.I.S. web app. "jarvis chat" starts the terminal chat.
DIR="$DIR"
export PATH="$NODE_DIR:$BIN:\$PATH"
if command -v ollama >/dev/null 2>&1 && ! curl -fs http://127.0.0.1:11434 >/dev/null 2>&1; then
  echo "Starting Ollama..."
  mkdir -p "\$DIR/logs"
  nohup ollama serve >"\$DIR/logs/ollama.log" 2>&1 &
fi
if [ "\${1:-}" = chat ]; then
  if [ ! -x "\$DIR/venv/bin/python" ]; then
    echo "The terminal chat is not installed. It needs Python 3.10 or newer."
    exit 1
  fi
  shift
  exec "\$DIR/venv/bin/python" "\$DIR/app/jarvis_chat.py" "\$@"
fi
if [ \$# -eq 0 ]; then set -- --open; fi
exec node "\$DIR/jarvis-web/server.mjs" "\$@"
LAUNCHER
chmod +x "$DIR/start-jarvis.sh"
mkdir -p "$BIN"
ln -sf "$DIR/start-jarvis.sh" "$BIN/jarvis"

for icon in "$SRC/jarvis_icon.png" "$ROOT/jarvis_icon.png"; do
  if [ -f "$icon" ]; then cp "$icon" "$DIR/jarvis_icon.png"; break; fi
done

if [ "$OS" = linux ]; then
  mkdir -p "$APPS"
  cat > "$APPS/jarvis.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=J.A.R.V.I.S.
Comment=Personal AI assistant
Exec="$DIR/start-jarvis.sh"
Icon=$DIR/jarvis_icon.png
Terminal=true
Categories=Utility;
DESKTOP
  ok "Added to the app menu"
else
  mkdir -p "$MAC_APP/Contents/MacOS"
  cat > "$MAC_APP/Contents/MacOS/JARVIS" <<MACAPP
#!/bin/bash
exec open -a Terminal "$DIR/start-jarvis.sh"
MACAPP
  chmod +x "$MAC_APP/Contents/MacOS/JARVIS"
  cat > "$MAC_APP/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>JARVIS</string>
  <key>CFBundleIdentifier</key><string>io.github.muhammadabuzarqureshi.jarvis</string>
  <key>CFBundleVersion</key><string>2.1.0</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleExecutable</key><string>JARVIS</string>
</dict>
</plist>
PLIST
  ok "Added ~/Applications/JARVIS.app"
fi

echo ""
echo "  J.A.R.V.I.S. is ready, Sir."
echo "    Web app:        jarvis          (http://localhost:5173)"
if [ -x "$DIR/venv/bin/python" ]; then echo "    Terminal chat:  jarvis chat"; fi
echo "    Remove:         bash install.sh --uninstall"
case ":$PATH:" in
  *":$BIN:"*) ;;
  *) warn "To use the command 'jarvis', add $BIN to your PATH. Until then, run $DIR/start-jarvis.sh" ;;
esac

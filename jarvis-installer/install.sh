#!/usr/bin/env bash
# ============================================================
#   J.A.R.V.I.S. — Universal Linux/macOS Installer v2.0
#   Supports: Ubuntu/Debian, Arch, Fedora/RHEL, macOS
# ============================================================
set -e

# ─── Colors ───────────────────────────────────────────────
CYAN='\033[0;36m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BOLD='\033[1m'
DIM='\033[2m'
RESET='\033[0m'

# ─── Config ───────────────────────────────────────────────
JARVIS_VERSION="2.0.0"
INSTALL_DIR="$HOME/.jarvis"
JARVIS_SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NODE_MIN_VERSION=18
PYTHON_MIN_VERSION="3.10"

# ─── Helpers ──────────────────────────────────────────────
banner() {
  clear
  echo -e "${CYAN}"
  cat << 'EOF'
     ██╗ █████╗ ██████╗ ██╗   ██╗██╗███████╗
     ██║██╔══██╗██╔══██╗██║   ██║██║██╔════╝
     ██║███████║██████╔╝██║   ██║██║███████╗
██   ██║██╔══██║██╔══██╗╚██╗ ██╔╝██║╚════██║
╚█████╔╝██║  ██║██║  ██║ ╚████╔╝ ██║███████║
 ╚════╝ ╚═╝  ╚═╝╚═╝  ╚═╝  ╚═══╝  ╚═╝╚══════╝
  Just A Rather Very Intelligent System
EOF
  echo -e "${RESET}"
  echo -e "${DIM}  Version ${JARVIS_VERSION} — Universal Installer${RESET}"
  echo -e "${CYAN}  ══════════════════════════════════════════${RESET}"
  echo ""
}

step() { echo -e "\n${CYAN}[${1}/${TOTAL_STEPS}]${RESET} ${BOLD}${2}${RESET}"; }
ok()   { echo -e "  ${GREEN}✔${RESET}  ${1}"; }
warn() { echo -e "  ${YELLOW}⚠${RESET}  ${1}"; }
fail() { echo -e "  ${RED}✖${RESET}  ${1}"; exit 1; }
info() { echo -e "  ${DIM}→  ${1}${RESET}"; }

detect_os() {
  if [[ "$OSTYPE" == "darwin"* ]]; then
    OS="macos"
    PKG_MANAGER="brew"
  elif [[ -f /etc/debian_version ]]; then
    OS="debian"
    PKG_MANAGER="apt"
  elif [[ -f /etc/arch-release ]]; then
    OS="arch"
    PKG_MANAGER="pacman"
  elif [[ -f /etc/fedora-release ]] || [[ -f /etc/redhat-release ]]; then
    OS="fedora"
    PKG_MANAGER="dnf"
  else
    OS="linux-generic"
    PKG_MANAGER="unknown"
  fi
  info "Detected OS: ${OS} (package manager: ${PKG_MANAGER})"
}

check_command() { command -v "$1" &>/dev/null; }

TOTAL_STEPS=7

# ══════════════════════════════════════════════════════════
banner
echo -e "${BOLD}  Welcome, Sir. J.A.R.V.I.S. Installation Protocol Initiated.${RESET}"
echo -e "${DIM}  This will install the full J.A.R.V.I.S. AI system on your machine.${RESET}"
echo ""
read -rp "  Press [ENTER] to continue or Ctrl+C to abort: "
echo ""

detect_os

# ─── STEP 1: System Dependencies ──────────────────────────
step 1 "Checking System Dependencies"

install_pkg() {
  local pkg="$1"
  info "Installing ${pkg}..."
  case "$PKG_MANAGER" in
    apt)     sudo apt-get install -y "$pkg" -q ;;
    pacman)  sudo pacman -S --noconfirm "$pkg" ;;
    dnf)     sudo dnf install -y "$pkg" -q ;;
    brew)    brew install "$pkg" ;;
    *)       warn "Cannot auto-install ${pkg}. Please install it manually." ;;
  esac
}

# Check curl
if ! check_command curl; then
  info "Installing curl..."
  install_pkg curl
fi
ok "curl available"

# Check git
if ! check_command git; then
  install_pkg git
fi
ok "git available"

# ─── STEP 2: Node.js ──────────────────────────────────────
step 2 "Node.js Runtime (v${NODE_MIN_VERSION}+)"

NODE_OK=false
if check_command node; then
  NODE_VER=$(node --version | sed 's/v//' | cut -d. -f1)
  if [[ "$NODE_VER" -ge "$NODE_MIN_VERSION" ]]; then
    ok "Node.js v$(node --version) found"
    NODE_OK=true
  else
    warn "Node.js v$(node --version) is too old. Need v${NODE_MIN_VERSION}+."
  fi
fi

if [[ "$NODE_OK" == "false" ]]; then
  info "Installing Node.js via nvm (Node Version Manager)..."
  if ! check_command nvm; then
    curl -fsSL https://raw.githubusercontent.com/nvm-sh/nvm/v0.39.7/install.sh | bash
    export NVM_DIR="$HOME/.nvm"
    # shellcheck disable=SC1090
    [ -s "$NVM_DIR/nvm.sh" ] && source "$NVM_DIR/nvm.sh"
  fi
  nvm install --lts
  nvm use --lts
  ok "Node.js $(node --version) installed via nvm"
fi

# ─── STEP 3: Python ───────────────────────────────────────
step 3 "Python Runtime (v${PYTHON_MIN_VERSION}+)"

PYTHON_CMD=""
for cmd in python3.12 python3.11 python3.10 python3 python; do
  if check_command "$cmd"; then
    VER=$("$cmd" --version 2>&1 | awk '{print $2}')
    MAJOR=$(echo "$VER" | cut -d. -f1)
    MINOR=$(echo "$VER" | cut -d. -f2)
    if [[ "$MAJOR" -ge 3 && "$MINOR" -ge 10 ]]; then
      PYTHON_CMD="$cmd"
      ok "Python $VER found ($cmd)"
      break
    fi
  fi
done

if [[ -z "$PYTHON_CMD" ]]; then
  info "Installing Python 3.10+..."
  case "$PKG_MANAGER" in
    apt)    sudo apt-get install -y python3 python3-pip python3-venv ;;
    pacman) sudo pacman -S --noconfirm python python-pip ;;
    dnf)    sudo dnf install -y python3 python3-pip ;;
    brew)   brew install python3 ;;
    *)      fail "Please install Python 3.10+ manually from https://python.org" ;;
  esac
  PYTHON_CMD="python3"
  ok "Python installed"
fi

# ─── STEP 4: Ollama AI Engine ─────────────────────────────
step 4 "Ollama AI Engine"

if check_command ollama; then
  OLLAMA_VER=$(ollama --version 2>&1 | grep -oP '\d+\.\d+\.\d+' | head -1)
  ok "Ollama ${OLLAMA_VER} already installed"
else
  info "Downloading and installing Ollama..."
  if [[ "$OS" == "macos" ]]; then
    info "On macOS — downloading Ollama.app..."
    curl -fsSL "https://ollama.com/download/Ollama-darwin.zip" -o /tmp/Ollama-darwin.zip
    unzip -q /tmp/Ollama-darwin.zip -d /tmp/ollama-mac
    cp -r /tmp/ollama-mac/Ollama.app /Applications/
    sudo ln -sf /Applications/Ollama.app/Contents/Resources/ollama /usr/local/bin/ollama
    ok "Ollama installed to /Applications/Ollama.app"
  else
    curl -fsSL https://ollama.com/install.sh | sh
    ok "Ollama installed successfully"
  fi
fi

# Start Ollama service in background if not running
if ! pgrep -x "ollama" > /dev/null; then
  info "Starting Ollama service..."
  nohup ollama serve > /tmp/ollama.log 2>&1 &
  sleep 3
fi
ok "Ollama service running on port 11434"

# Model Selection Menu
echo ""
echo -e "${CYAN}  ─── Local AI Model Selection ───────────────────${RESET}"
echo -e "  Select local AI model(s) to download:"
echo -e "   [1] qwen2.5-coder:1.5b (Fast Coding - ~1.0 GB) ${GREEN}[Default]${RESET}"
echo -e "   [2] llama3:8b (Meta General AI - ~4.7 GB)"
echo -e "   [3] deepseek-r1:14b (Reasoning & Math - ~9.0 GB)"
echo -e "   [4] qwen2.5-coder:14b (Pro Coding - ~9.0 GB)"
echo -e "   [5] gemma2:9b (Google General AI - ~5.4 GB)"
echo -e "   [6] phi4 (Microsoft Phi-4 14B - ~9.1 GB)"
echo -e "   [A] Select ALL Models"
echo -e "   [S] Skip downloading models"
echo ""
read -rp "  Enter choices separated by spaces or commas (e.g. '1 3' or 'A') [Default: 1]: " MODEL_CHOICE

if [[ -z "$MODEL_CHOICE" ]]; then
  MODEL_CHOICE="1"
fi

CHOSEN_MODELS=()
case "${MODEL_CHOICE^^}" in
  A|ALL)
    CHOSEN_MODELS=("qwen2.5-coder:1.5b" "llama3:8b" "deepseek-r1:14b" "qwen2.5-coder:14b" "gemma2:9b" "phi4")
    ;;
  S|SKIP)
    info "Skipping model download."
    ;;
  *)
    for choice in $(echo "$MODEL_CHOICE" | tr ',' ' '); do
      case "$choice" in
        1) CHOSEN_MODELS+=("qwen2.5-coder:1.5b") ;;
        2) CHOSEN_MODELS+=("llama3:8b") ;;
        3) CHOSEN_MODELS+=("deepseek-r1:14b") ;;
        4) CHOSEN_MODELS+=("qwen2.5-coder:14b") ;;
        5) CHOSEN_MODELS+=("gemma2:9b") ;;
        6) CHOSEN_MODELS+=("phi4") ;;
        *) CHOSEN_MODELS+=("$choice") ;;
      esac
    done
    ;;
esac

if [[ ${#CHOSEN_MODELS[@]} -gt 0 ]]; then
  for model in "${CHOSEN_MODELS[@]}"; do
    info "Pulling AI model: ${model}..."
    ollama pull "$model"
    ok "Downloaded ${model}"
  done
fi

# ─── STEP 5: Install JARVIS Web App ───────────────────────
step 5 "Building J.A.R.V.I.S. Web Interface"

mkdir -p "$INSTALL_DIR"

# Copy source files
info "Copying application files..."
cp -r "${JARVIS_SRC_DIR}/jarvis-web" "$INSTALL_DIR/jarvis-web"
info "Installing npm dependencies..."
cd "$INSTALL_DIR/jarvis-web"
npm install --silent
info "Building production bundle..."
npm run build --silent
ok "Web interface built successfully → $INSTALL_DIR/jarvis-web/dist"

# ─── STEP 6: Create Launch Scripts & Shortcuts ────────────
step 6 "Creating Launcher & Desktop Shortcut"

# Create the main launcher script
cat > "$INSTALL_DIR/start-jarvis.sh" << 'LAUNCHER'
#!/usr/bin/env bash
# J.A.R.V.I.S. Launcher

CYAN='\033[0;36m'
RESET='\033[0m'

echo -e "${CYAN}  ⚡ J.A.R.V.I.S. Initializing...${RESET}"

# Start Ollama if not running
if ! pgrep -x "ollama" > /dev/null 2>&1; then
  echo "  → Starting Ollama AI Engine..."
  nohup ollama serve > /tmp/ollama-jarvis.log 2>&1 &
  sleep 2
fi

# Serve the built React frontend using a simple static server
JARVIS_DIR="$HOME/.jarvis"
cd "$JARVIS_DIR/jarvis-web"

# Use npx serve or vite preview to serve the dist build
if command -v npx &>/dev/null; then
  echo "  → Serving J.A.R.V.I.S. on http://localhost:5173"
  echo ""
  echo "  Open your browser and go to: http://localhost:5173"
  echo "  Press Ctrl+C to shut down J.A.R.V.I.S."
  echo ""
  npx --yes serve dist -l 5173 --single 2>/dev/null || npm run preview -- --port 5173 --host
else
  npm run preview -- --port 5173 --host
fi
LAUNCHER

chmod +x "$INSTALL_DIR/start-jarvis.sh"

# Create a system-wide bin alias
if [[ -d /usr/local/bin ]]; then
  sudo ln -sf "$INSTALL_DIR/start-jarvis.sh" /usr/local/bin/jarvis
  ok "Global command 'jarvis' created → type 'jarvis' in any terminal"
elif [[ -d "$HOME/.local/bin" ]]; then
  mkdir -p "$HOME/.local/bin"
  ln -sf "$INSTALL_DIR/start-jarvis.sh" "$HOME/.local/bin/jarvis"
  ok "Command 'jarvis' added to ~/.local/bin"
fi

# ── Desktop shortcut (Linux XDG) ──────────────────────────
if [[ "$OS" != "macos" ]] && [[ -n "$XDG_DATA_HOME" || -d "$HOME/.local/share" ]]; then
  DESKTOP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
  mkdir -p "$DESKTOP_DIR"

  ICON_PATH="$INSTALL_DIR/jarvis_icon.png"
  [[ -f "${JARVIS_SRC_DIR}/jarvis_icon.png" ]] && cp "${JARVIS_SRC_DIR}/jarvis_icon.png" "$ICON_PATH"

  cat > "$DESKTOP_DIR/jarvis.desktop" << DESKTOP
[Desktop Entry]
Type=Application
Version=1.0
Name=J.A.R.V.I.S.
Comment=Just A Rather Very Intelligent System — AI Assistant
Exec=bash -c "$INSTALL_DIR/start-jarvis.sh; xdg-open http://localhost:5173"
Icon=${ICON_PATH}
Terminal=true
Categories=Utility;Science;
Keywords=AI;Chat;Jarvis;Ollama;
StartupNotify=true
DESKTOP

  chmod +x "$DESKTOP_DIR/jarvis.desktop"
  update-desktop-database "$DESKTOP_DIR" 2>/dev/null || true
  ok "Desktop launcher created (search 'JARVIS' in your app menu)"
fi

# ── macOS .app bundle ──────────────────────────────────────
if [[ "$OS" == "macos" ]]; then
  APP_BUNDLE="$HOME/Applications/JARVIS.app"
  mkdir -p "$APP_BUNDLE/Contents/MacOS"
  mkdir -p "$APP_BUNDLE/Contents/Resources"

  cat > "$APP_BUNDLE/Contents/MacOS/JARVIS" << 'MACAPP'
#!/bin/bash
open http://localhost:5173 &
exec "$HOME/.jarvis/start-jarvis.sh"
MACAPP
  chmod +x "$APP_BUNDLE/Contents/MacOS/JARVIS"

  cat > "$APP_BUNDLE/Contents/Info.plist" << 'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key>        <string>JARVIS</string>
  <key>CFBundleIdentifier</key>  <string>com.jarvis.ai</string>
  <key>CFBundleVersion</key>     <string>2.0.0</string>
  <key>CFBundleExecutable</key>  <string>JARVIS</string>
  <key>CFBundleIconFile</key>    <string>AppIcon</string>
</dict>
</plist>
PLIST

  [[ -f "${JARVIS_SRC_DIR}/jarvis_icon.png" ]] && cp "${JARVIS_SRC_DIR}/jarvis_icon.png" "$APP_BUNDLE/Contents/Resources/AppIcon.png"
  ok "macOS app bundle created at ~/Applications/JARVIS.app"
fi

# ─── STEP 7: Final Summary ────────────────────────────────
step 7 "Installation Complete"

echo ""
echo -e "${CYAN}  ╔══════════════════════════════════════════════╗${RESET}"
echo -e "${CYAN}  ║${RESET}  ${BOLD}J.A.R.V.I.S. is ready for deployment, Sir.${RESET}  ${CYAN}║${RESET}"
echo -e "${CYAN}  ╚══════════════════════════════════════════════╝${RESET}"
echo ""
echo -e "  ${GREEN}▶ Start J.A.R.V.I.S.:${RESET}  ${BOLD}jarvis${RESET}  (or run $INSTALL_DIR/start-jarvis.sh)"
echo -e "  ${GREEN}▶ Open in browser:${RESET}   ${BOLD}http://localhost:5173${RESET}"
if [[ "$OS" == "macos" ]]; then
  echo -e "  ${GREEN}▶ macOS App:${RESET}        Open ~/Applications/JARVIS.app"
else
  echo -e "  ${GREEN}▶ App Menu:${RESET}         Search 'JARVIS' in your application launcher"
fi
echo ""
echo -e "  ${DIM}To pull more AI models:  ollama pull <model-name>${RESET}"
echo -e "  ${DIM}Available models at:     https://ollama.com/library${RESET}"
echo ""

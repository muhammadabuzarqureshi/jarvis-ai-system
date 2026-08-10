#!/usr/bin/env bash
# ============================================================
#  J.A.R.V.I.S. — Package Builder
#  Builds self-contained installers for all platforms
#  Run this on each target OS to produce its installer binary
# ============================================================
set -e

CYAN='\033[0;36m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'
RED='\033[0;31m'; BOLD='\033[1m'; RESET='\033[0m'

INSTALLER_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TESTS_DIR="$(dirname "$INSTALLER_DIR")"
JARVIS_WEB="$TESTS_DIR/jarvis-web"

log()  { echo -e "${CYAN}[BUILD]${RESET} ${1}"; }
ok()   { echo -e "${GREEN}  ✔${RESET} ${1}"; }
warn() { echo -e "${YELLOW}  ⚠${RESET} ${1}"; }
fail() { echo -e "${RED}  ✖${RESET} ${1}"; exit 1; }

echo ""
echo -e "${CYAN}${BOLD}"
echo "  ╔═══════════════════════════════════════╗"
echo "  ║   J.A.R.V.I.S.  Package Builder       ║"
echo "  ╚═══════════════════════════════════════╝"
echo -e "${RESET}"

# ── Step 1: Build React app ───────────────────────────────
log "Building React production bundle..."
cd "$JARVIS_WEB"
npm install --silent
npm run build --silent
ok "React build complete → $JARVIS_WEB/dist"

# Copy built jarvis-web into the installer directory
log "Staging application files..."
STAGE="$INSTALLER_DIR"
mkdir -p "$STAGE/jarvis-web"
cp -r "$JARVIS_WEB/src"          "$STAGE/jarvis-web/"
cp -r "$JARVIS_WEB/public"       "$STAGE/jarvis-web/" 2>/dev/null || true
cp -r "$JARVIS_WEB/dist"         "$STAGE/jarvis-web/"
cp    "$JARVIS_WEB/package.json" "$STAGE/jarvis-web/"
cp    "$JARVIS_WEB/vite.config.js" "$STAGE/jarvis-web/"
cp    "$JARVIS_WEB/index.html"   "$STAGE/jarvis-web/"
cp -r "$JARVIS_WEB/node_modules" "$STAGE/jarvis-web/" 2>/dev/null || warn "node_modules not copied (they'll be installed during setup)"

# Copy icon
[[ -f "$TESTS_DIR/jarvis_icon.png" ]] && cp "$TESTS_DIR/jarvis_icon.png" "$STAGE/"
ok "Files staged in $STAGE"

# ── Step 2: Install PyInstaller ───────────────────────────
log "Installing PyInstaller..."
pip install pyinstaller pillow --quiet
ok "PyInstaller ready"

# ── Step 3: Build GUI installer binary ───────────────────
log "Compiling GUI installer binary (this takes ~1 min)..."

cd "$INSTALLER_DIR"

PLATFORM=$(uname -s)
BINARY_NAME="JarvisInstaller"

pyinstaller \
  --onefile \
  --windowed \
  --name "$BINARY_NAME" \
  --add-data "jarvis-web:jarvis-web" \
  --add-data "install.sh:." \
  --add-data "install-windows.bat:." \
  $([ -f jarvis_icon.png ] && echo "--add-data jarvis_icon.png:." || echo "") \
  $([ -f jarvis_icon.ico ] && echo "--icon jarvis_icon.ico" || echo "") \
  --noconfirm \
  --clean \
  install_gui.py

ok "Binary built: dist/${BINARY_NAME}"

# ── Step 4: Package into release archive ─────────────────
log "Creating release archive..."

RELEASE_DIR="$INSTALLER_DIR/release"
mkdir -p "$RELEASE_DIR"

case "$PLATFORM" in
  Linux*)
    ARCHIVE="${RELEASE_DIR}/JarvisInstaller-linux-x86_64.tar.gz"
    cp "dist/$BINARY_NAME" "$RELEASE_DIR/"
    chmod +x "$RELEASE_DIR/$BINARY_NAME"
    cp install.sh "$RELEASE_DIR/"
    chmod +x "$RELEASE_DIR/install.sh"
    tar -czf "$ARCHIVE" -C "$RELEASE_DIR" "$BINARY_NAME" install.sh
    ok "Linux release → $ARCHIVE"
    echo ""
    echo -e "${BOLD}  → Run on target Linux machine:${RESET}"
    echo -e "     ${CYAN}./JarvisInstaller${RESET}   (GUI installer)"
    echo -e "     ${CYAN}bash install.sh${RESET}     (terminal installer)"
    ;;
  Darwin*)
    ARCHIVE="${RELEASE_DIR}/JarvisInstaller-macOS.tar.gz"
    cp "dist/$BINARY_NAME" "$RELEASE_DIR/"
    chmod +x "$RELEASE_DIR/$BINARY_NAME"
    cp install.sh "$RELEASE_DIR/"
    chmod +x "$RELEASE_DIR/install.sh"
    tar -czf "$ARCHIVE" -C "$RELEASE_DIR" "$BINARY_NAME" install.sh
    ok "macOS release → $ARCHIVE"
    echo ""
    echo -e "${BOLD}  → Run on target macOS machine:${RESET}"
    echo -e "     ${CYAN}./JarvisInstaller${RESET}   (GUI installer)"
    echo -e "     ${CYAN}bash install.sh${RESET}     (terminal installer)"
    ;;
  MINGW*|CYGWIN*|MSYS*)
    ARCHIVE="${RELEASE_DIR}/JarvisInstaller-Windows.zip"
    cp "dist/${BINARY_NAME}.exe" "$RELEASE_DIR/"
    cp install-windows.bat "$RELEASE_DIR/"
    cd "$RELEASE_DIR"
    zip -q "$ARCHIVE" "${BINARY_NAME}.exe" install-windows.bat
    cd - >/dev/null
    ok "Windows release → $ARCHIVE"
    echo ""
    echo -e "${BOLD}  → Run on target Windows machine:${RESET}"
    echo -e "     ${CYAN}JarvisInstaller.exe${RESET}    (GUI installer — recommended)"
    echo -e "     ${CYAN}install-windows.bat${RESET}    (Run as Administrator)"
    ;;
esac

echo ""
echo -e "${CYAN}  ══════════════════════════════════════════${RESET}"
echo -e "${GREEN}  ✔  BUILD COMPLETE! Packages ready in:${RESET}"
echo -e "     ${BOLD}$RELEASE_DIR/${RESET}"
echo -e "${CYAN}  ══════════════════════════════════════════${RESET}"
echo ""

#!/usr/bin/env python3
"""
J.A.R.V.I.S. Release Packager v2.0.0
Assembles and bundles the complete J.A.R.V.I.S. release archive containing:
  - Interactive GUI Installer with Model Selector (install_gui.py)
  - Interactive Terminal Installers (install.sh & install-windows.bat)
  - Full Web Application (jarvis-web)
  - Release Documentation (README_RELEASE.md)
"""

import os
import sys
import shutil
import zipfile
import tarfile
import subprocess
from pathlib import Path

BASE_DIR    = Path(__file__).parent.resolve()
JARVIS_WEB  = BASE_DIR / "jarvis-web"
DIST_DIR    = BASE_DIR / "dist"
RELEASE_DIR = DIST_DIR / "release"
STAGE_DIR   = DIST_DIR / "Jarvis-Release-v2.0.0"

VERSION = "2.0.0"

def log(msg, color="36"):
    print(f"\033[{color}m[RELEASE BUILDER]\033[0m {msg}")

def main():
    log(f"Starting J.A.R.V.I.S. Release Packaging v{VERSION}...")

    # 1. Clean previous staging & dist
    if STAGE_DIR.exists():
        shutil.rmtree(STAGE_DIR)
    STAGE_DIR.mkdir(parents=True, exist_ok=True)
    RELEASE_DIR.mkdir(parents=True, exist_ok=True)

    # 2. Build React Web App
    log("Building React Web Frontend...")
    if (JARVIS_WEB / "package.json").exists():
        subprocess.run("npm install --silent", cwd=str(JARVIS_WEB), shell=True, check=True)
        subprocess.run("npm run build --silent", cwd=str(JARVIS_WEB), shell=True, check=True)
        log("React production build complete.", "32")
    else:
        log("Warning: jarvis-web package.json not found!", "33")

    # 3. Stage Installer Files & Assets
    log("Staging release files...")

    files_to_copy = [
        "README_RELEASE.md",
        "jarvis_icon.png",
        "jarvis_icon.ico",
        ".gitignore"
    ]

    for fname in files_to_copy:
        src = BASE_DIR / fname
        if src.exists():
            shutil.copy2(str(src), str(STAGE_DIR / fname))
            log(f"  • Copied {fname}")

    # Copy installers from jarvis-installer directory
    installer_dir = BASE_DIR / "jarvis-installer"
    for fname in ["install_gui.py", "install.sh", "install-windows.bat"]:
        src = installer_dir / fname
        if not src.exists():
            src = BASE_DIR / fname
        if src.exists():
            shutil.copy2(str(src), str(STAGE_DIR / fname))
            if fname.endswith(".sh") or fname.endswith(".py"):
                os.chmod(str(STAGE_DIR / fname), 0o755)
            log(f"  • Copied installer: {fname}")

    # Copy jarvis-web
    dest_web = STAGE_DIR / "jarvis-web"
    if dest_web.exists():
        shutil.rmtree(dest_web)
    
    # Exclude node_modules from payload to keep release zip light
    def ignore_patterns(path, names):
        return ["node_modules", ".git", ".next"] if "node_modules" in names else []

    shutil.copytree(str(JARVIS_WEB), str(dest_web), ignore=shutil.ignore_patterns("node_modules", ".git"))
    log("  • Copied jarvis-web source & dist bundle")

    # 4. Create ZIP Archive (Cross-Platform / Windows)
    zip_path = RELEASE_DIR / f"Jarvis-Release-v{VERSION}.zip"
    log(f"Creating ZIP package → {zip_path.name}...")
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for root, _, files in os.walk(STAGE_DIR):
            for file in files:
                abs_file = Path(root) / file
                rel_file = abs_file.relative_to(DIST_DIR)
                zipf.write(abs_file, arcname=rel_file)
    log(f"✔ ZIP release created successfully ({zip_path.stat().st_size / (1024*1024):.2f} MB)", "32")

    # 5. Create Tarball Archive (Linux / macOS)
    tar_path = RELEASE_DIR / f"Jarvis-Release-v{VERSION}.tar.gz"
    log(f"Creating TAR.GZ package → {tar_path.name}...")
    with tarfile.open(tar_path, "w:gz") as tar:
        tar.add(STAGE_DIR, arcname=STAGE_DIR.name)
    log(f"✔ TAR.GZ release created successfully ({tar_path.stat().st_size / (1024*1024):.2f} MB)", "32")

    print("\n" + "="*60)
    log(f"RELEASE PACKAGING COMPLETE! Version {VERSION}", "32")
    log(f"Release files ready in: {RELEASE_DIR}", "32")
    print(f"  1. {zip_path}")
    print(f"  2. {tar_path}")
    print("="*60 + "\n")

if __name__ == "__main__":
    main()

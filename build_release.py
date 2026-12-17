#!/usr/bin/env python3
"""Builds the J.A.R.V.I.S. release files into dist/release.

    python build_release.py          .zip and .tar.gz with the built web app
    python build_release.py --gui    also one installer program for this system
                                     (needs: pip install pyinstaller)

Only the files listed here go into a release. Settings and keys are never
included: they are stored in the home folder, not in this one.
"""

import argparse
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

VERSION = "2.1.0"
BASE = Path(__file__).resolve().parent
WEB = BASE / "jarvis-web"
DIST = BASE / "dist"
NAME = f"Jarvis-{VERSION}"

PYTHON_FILES = ["jarvis.py", "jarvis_agency.py", "jarvis_chat.py", "jarvis_core.py", "jarvis_memory.py",
                "jarvis_voice.py"]
FILES = [*PYTHON_FILES, "requirements.txt", "requirements-voice.txt", "LICENSE", "README.md",
         "jarvis_icon.png", "jarvis_icon.ico"]
INSTALLER_FILES = ["install.sh", "install-windows.bat", "install-windows.ps1", "install_gui.py", "models.txt"]


def run(command, folder):
    program = shutil.which(command[0])
    if not program:
        sys.exit(f"{command[0]} is not installed.")
    subprocess.run([program, *command[1:]], cwd=folder, check=True)


def build_web():
    print("Building the web app...")
    run(["npm", "ci", "--no-audit", "--no-fund"], WEB)
    run(["npm", "run", "build"], WEB)


def stage(target):
    """Copies exactly the files of a release."""
    if target.exists():
        shutil.rmtree(target)
    (target / "jarvis-web").mkdir(parents=True)
    for name in FILES:
        shutil.copy2(BASE / name, target / name)
    for name in INSTALLER_FILES:
        shutil.copy2(BASE / "jarvis-installer" / name, target / name)
    shutil.copy2(WEB / "server.mjs", target / "jarvis-web")
    shutil.copytree(WEB / "dist", target / "jarvis-web" / "dist")


def archive(folder, release):
    files = sorted(p for p in folder.rglob("*") if p.is_file())
    zip_path = release / f"{NAME}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as out:
        for path in files:
            out.write(path, path.relative_to(folder.parent))

    def mode(info):
        info.uid = info.gid = 0
        info.uname = info.gname = ""
        info.mode = 0o755 if info.isdir() or info.name.endswith(".sh") else 0o644
        return info

    tar_path = release / f"{NAME}.tar.gz"
    with tarfile.open(tar_path, "w:gz") as out:
        out.add(folder, folder.name, filter=mode)
    return [zip_path, tar_path]


def build_gui(folder, release):
    """Packs the installer window and all files into one program."""
    name = f"JarvisInstaller-{platform.system().lower()}-{platform.machine().lower()}"
    data = []
    for item in sorted(folder.iterdir()):
        if item.name != "install_gui.py":
            target = item.name if item.is_dir() else "."
            data += ["--add-data", f"{item}{os.pathsep}{target}"]
    subprocess.run([sys.executable, "-m", "PyInstaller", "--onefile", "--windowed", "--noconfirm", "--clean",
                    "--name", name, "--icon", str(folder / "jarvis_icon.ico"),
                    "--distpath", str(release), "--workpath", str(DIST / "build"), "--specpath", str(DIST / "build"),
                    *data, str(folder / "install_gui.py")], check=True)
    return [p for p in release.glob(f"{name}*") if p.is_file()]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--gui", action="store_true", help="also build the installer program for this system")
    options = parser.parse_args()

    build_web()
    release = DIST / "release"
    release.mkdir(parents=True, exist_ok=True)
    folder = DIST / NAME
    stage(folder)
    made = archive(folder, release)
    if options.gui:
        made += build_gui(folder, release)
    print("\nReady:")
    for path in made:
        print(f"  {path}  ({path.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()

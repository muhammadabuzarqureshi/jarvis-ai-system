#!/usr/bin/env python3
"""Builds a Windows package of the terminal chat that brings its own Python.

    python package_for_windows.py                 about 30 MB
      --voice        also the packages for speaking (about 300 MB more)
      --ollama       also the Ollama installer (more than 1 GB)
      --models       also the Ollama models of this computer (can be very large)

Works on any system. The result is jarvis_windows_package/. Copy that folder
to a Windows PC and run install.bat, or make one setup program from it with
Inno Setup: iscc jarvis_lightweight_installer\\jarvis_setup.iss

Only the files listed here are copied. Settings and keys are never included.
"""

import argparse
import hashlib
import io
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

from build_release import BASE, PYTHON_FILES

PACKAGE = BASE / "jarvis_windows_package"
TEMPLATES = BASE / "jarvis_lightweight_installer"

PYTHON = "3.13.17"
PYTHON_URL = f"https://www.python.org/ftp/python/{PYTHON}/python-{PYTHON}-embed-amd64.zip"
PYTHON_SHA256 = "9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38"
OLLAMA_URL = "https://ollama.com/download/OllamaSetup.exe"


def add_python():
    print(f"Downloading Python {PYTHON}...")
    with urllib.request.urlopen(PYTHON_URL, timeout=120) as answer:
        data = answer.read()
    if hashlib.sha256(data).hexdigest() != PYTHON_SHA256:
        sys.exit("The Python download does not have the expected checksum.")
    folder = PACKAGE / "python"
    zipfile.ZipFile(io.BytesIO(data)).extractall(folder)
    # This file is the whole search path of the embedded Python.
    short = "".join(PYTHON.split(".")[:2])
    (folder / f"python{short}._pth").write_text(f"python{short}.zip\n.\n..\\packages\n..\\app\n", encoding="ascii")


def add_packages(requirements):
    print("Downloading the Python packages for Windows...")
    subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
                    "--target", str(PACKAGE / "packages"), "--only-binary=:all:", "--platform", "win_amd64",
                    "--python-version", ".".join(PYTHON.split(".")[:2]), "--implementation", "cp",
                    "-r", str(BASE / requirements)], check=True)


def add_ollama():
    print("Downloading the Ollama installer...")
    (PACKAGE / "ollama").mkdir()
    with urllib.request.urlopen(OLLAMA_URL, timeout=120) as answer, \
            open(PACKAGE / "ollama" / "OllamaSetup.exe", "wb") as out:
        shutil.copyfileobj(answer, out)


def add_models():
    source = Path.home() / ".ollama" / "models"
    if not source.is_dir():
        sys.exit(f"There are no Ollama models in {source}")
    print("Copying the Ollama models...")
    shutil.copytree(source, PACKAGE / "models")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("voice", "ollama", "models"):
        parser.add_argument(f"--{name}", action="store_true")
    options = parser.parse_args()

    if PACKAGE.exists():
        shutil.rmtree(PACKAGE)
    (PACKAGE / "app").mkdir(parents=True)
    for name in PYTHON_FILES:
        shutil.copy2(BASE / name, PACKAGE / "app" / name)
    for name in ("install.bat", "launch.bat", "download_models.bat"):
        shutil.copy2(TEMPLATES / name, PACKAGE / name)
    shutil.copy2(BASE / "jarvis_icon.ico", PACKAGE)
    shutil.copy2(BASE / "LICENSE", PACKAGE)

    add_python()
    add_packages("requirements-voice.txt" if options.voice else "requirements.txt")
    if options.ollama:
        add_ollama()
    if options.models:
        add_models()
    print(f"\nReady: {PACKAGE}")


if __name__ == "__main__":
    main()

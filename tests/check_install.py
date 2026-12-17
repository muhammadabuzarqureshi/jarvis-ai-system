"""Checks an installed J.A.R.V.I.S. (used by GitHub Actions, after the installer).

    python tests/check_install.py                a fake Ollama answers
    python tests/check_install.py --model NAME   the real Ollama answers
    python tests/check_install.py --removed      nothing may be left
"""

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from fake_ollama import FakeOllama

WINDOWS = os.name == "nt"
HOME = Path.home()
DIR = Path(os.environ["LOCALAPPDATA"], "JARVIS") if WINDOWS else HOME / ".jarvis"
START = DIR / ("jarvis.bat" if WINDOWS else "start-jarvis.sh")
URL = "http://localhost:5199"


def shortcuts():
    if WINDOWS:
        return [HOME / "Desktop" / "JARVIS.lnk",
                Path(os.environ["APPDATA"], "Microsoft/Windows/Start Menu/Programs/JARVIS.lnk")]
    if sys.platform == "darwin":
        return [HOME / "Applications/JARVIS.app/Contents/MacOS/JARVIS", HOME / ".local/bin/jarvis"]
    return [HOME / ".local/share/applications/jarvis.desktop", HOME / ".local/bin/jarvis"]


def user_path():
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
        return winreg.QueryValueEx(key, "Path")[0].split(";")


def get(path, data=None, headers=None):
    body = json.dumps(data).encode() if data else None
    request = urllib.request.Request(URL + path, body, {"Content-Type": "application/json", **(headers or {})})
    with urllib.request.urlopen(request, timeout=600) as answer:
        return answer.read().decode()


def check(text, good):
    print(("ok    " if good else "FAIL  ") + text, flush=True)
    if not good:
        sys.exit(1)


def check_web(model):
    server = subprocess.Popen([str(START), "serve"], env={**os.environ, "PORT": "5199"}, stdin=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                page = get("/")
                break
            except urllib.error.URLError:
                time.sleep(0.5)
        else:
            check("the web app starts", False)
        check("the web app starts", "J.A.R.V.I.S." in page)
        check("the app finds the models", model in [m["name"] for m in json.loads(get("/api/tags"))["models"]])
        answer = get("/api/chat", {"model": model, "messages": [{"role": "user", "content": "Say hello."}]})
        text = "".join(json.loads(line).get("message", {}).get("content", "") for line in answer.splitlines())
        print("      answer:", text.strip()[:200])
        check("the AI answers through the web app", bool(text.strip()))
        try:
            get("/api/tags", headers={"Origin": "https://example.com"})
            check("other websites are blocked", False)
        except urllib.error.HTTPError as err:
            check("other websites are blocked", err.code == 403)
    finally:
        if WINDOWS:
            subprocess.run(["taskkill", "/t", "/f", "/pid", str(server.pid)], check=False, capture_output=True)
        else:
            server.terminate()
        server.wait()


def check_chat(model):
    lines = f"/model local {model}\nSay hello.\nwhat time is it\n/exit\n"
    result = subprocess.run([str(START), "chat", "--mute"], input=lines, capture_output=True, text=True,
                            encoding="utf-8", timeout=900, check=False)
    print(result.stdout[-1500:], result.stderr[-1500:])
    out = result.stdout
    check("the terminal chat works", result.returncode == 0 and "It is currently" in out and "Powering down" in out
          and "cannot reach" not in out and "not installed" not in out)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model")
    parser.add_argument("--removed", action="store_true")
    options = parser.parse_args()

    for path in shortcuts():
        check(f"{'no ' if options.removed else ''}shortcut {path.name}", path.exists() != options.removed)
    if WINDOWS:
        check("PATH entry", (str(DIR) in user_path()) != options.removed)
        check("the old PATH is still there", len(user_path()) > 1)
    if options.removed:
        check("no program files", not any((DIR / name).exists() for name in ("jarvis-web", "app", "venv")))
        return

    check("no nested copy", not (DIR / "jarvis-web" / "jarvis-web").exists())
    fake = None if options.model else FakeOllama(11434)
    try:
        model = options.model or fake.models[0]
        check_web(model)
        check_chat(model)
    finally:
        if fake:
            fake.close()


if __name__ == "__main__":
    main()

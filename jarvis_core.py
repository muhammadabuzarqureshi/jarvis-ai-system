"""Shared parts of J.A.R.V.I.S.: settings, AI calls and system commands.

Works on Windows, Linux and macOS. Only needs `requests` and `psutil`.
"""

import datetime
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import urllib.parse
import webbrowser
from pathlib import Path

import requests

BASE_DIR = Path(__file__).resolve().parent
SYSTEM = platform.system()  # "Windows", "Linux" or "Darwin"

DEFAULT_MODEL = "qwen2.5-coder:1.5b"
NVIDIA_URL = "https://integrate.api.nvidia.com/v1"

# (connect, read) in seconds. Loading a big local model can take minutes.
TIMEOUT = (5, 600)

DEFAULT_CONFIG = {
    "provider": "ollama",
    "model": DEFAULT_MODEL,
    "nvidia_api_key": "",
    "ollama_url": "http://127.0.0.1:11434",
    # False: voice and speech recognition run on this computer.
    # True: answers are read by a Microsoft voice and speech is sent to Google.
    "online_speech": False,
}

SYSTEM_PROMPT = (
    "You are J.A.R.V.I.S., a personal AI assistant in the style of the one from Iron Man. "
    "Address the user as 'Sir'. Keep responses concise, polite and helpful. "
    "If you are not sure about something, say so. "
    "When the user asks for code or a website, give complete, working code without placeholders."
)


class AIError(Exception):
    """An AI call failed. The message is written for the user."""


# ── Settings ────────────────────────────────────────────────

def data_dir():
    """Folder for settings and memory. Outside the code, so it is never packaged."""
    path = Path(os.environ.get("JARVIS_HOME") or Path.home() / ".jarvis")
    path.mkdir(parents=True, exist_ok=True)
    return path


def config_path():
    return data_dir() / "jarvis_config.json"


def _read_json(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def load_config():
    path = config_path()
    # Older versions kept the settings next to the code.
    saved = _read_json(path if path.exists() else BASE_DIR / "jarvis_config.json")
    return {**DEFAULT_CONFIG, **saved}


def save_config(config):
    path = config_path()
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(config, indent=4), encoding="utf-8")
    if SYSTEM != "Windows":
        temp.chmod(0o600)  # the file can hold an API key
    os.replace(temp, path)


def nvidia_key(config):
    return (config.get("nvidia_api_key") or os.environ.get("NVIDIA_API_KEY") or "").strip()


def ollama_url(config):
    return (config.get("ollama_url") or DEFAULT_CONFIG["ollama_url"]).rstrip("/")


# ── Text ────────────────────────────────────────────────────

def clean_response(text):
    """Removes the model's thinking, also when it was cut off."""
    text = re.sub(r"<think>.*?(</think>|$)", "", text, flags=re.DOTALL)
    return text.replace("</think>", "").strip()


def speakable(text):
    """Turns an answer into something a voice can read."""
    text = clean_response(text)
    text = re.sub(r"```.*?(```|$)", " here is the code, Sir. ", text, flags=re.DOTALL)
    text = re.sub(r"[*_`#|]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


# ── Models ──────────────────────────────────────────────────

def local_models(config):
    """Names of the installed Ollama models, or [] when Ollama is not running."""
    try:
        res = requests.get(f"{ollama_url(config)}/api/tags", timeout=3)
        res.raise_for_status()
        return [m["name"] for m in res.json().get("models", []) if m.get("name")]
    except (requests.RequestException, ValueError):
        return []


def is_cloud_model(name):
    """Ollama can also list models that run on its servers instead of here."""
    return name.endswith((":cloud", "-cloud"))


# The NVIDIA list also has models that do not chat.
_NOT_CHAT = re.compile(
    r"embed|clip|nemoguard|safety|detector|calibration|translate|pii|ocr|parse|reward|rerank|retriever",
    re.IGNORECASE,
)


def nvidia_models():
    """Chat models NVIDIA offers right now."""
    try:
        res = requests.get(f"{NVIDIA_URL}/models", timeout=10)
        res.raise_for_status()
        names = [m["id"] for m in res.json().get("data", []) if m.get("id")]
    except (requests.RequestException, ValueError):
        return []
    return sorted({n for n in names if not _NOT_CHAT.search(n)})


# ── AI calls ────────────────────────────────────────────────

def _error_text(res):
    try:
        error = res.json().get("error", "")
        return error.get("message", "") if isinstance(error, dict) else str(error)
    except (ValueError, AttributeError):
        return ""


def _post(url, payload, what, headers=None):
    try:
        res = requests.post(url, json=payload, headers=headers, stream=True, timeout=TIMEOUT)
    except requests.RequestException as err:
        if what == "Ollama":
            raise AIError("I cannot reach Ollama, Sir. Please start it with 'ollama serve'.") from err
        raise AIError(f"I cannot reach {what}, Sir. Please check the internet connection.") from err
    if res.status_code == 200:
        return res

    detail = _error_text(res)
    if what == "Ollama" and res.status_code == 404:
        raise AIError(f"The model '{payload['model']}' is not installed, Sir. "
                      f"Run 'ollama pull {payload['model']}' or choose another with /model.")
    if what == "NVIDIA" and res.status_code in (401, 403):
        raise AIError("NVIDIA did not accept the API key, Sir. Set a new one with /apikey.")
    if what == "NVIDIA" and res.status_code == 404:
        raise AIError(f"NVIDIA no longer offers '{payload['model']}', Sir. Choose another with /model.")
    raise AIError(f"{what} answered with an error ({res.status_code}), Sir. {detail[:200]}".strip())


def stream_chat(messages, config, provider=None, model=None, temperature=None):
    """Sends a chat and yields the answer piece by piece."""
    provider = provider or config["provider"]
    model = model or config["model"]

    if provider == "nvidia":
        key = nvidia_key(config)
        if not key:
            raise AIError("I need an NVIDIA API key for this model, Sir. Set it with /apikey.")
        payload = {"model": model, "messages": messages, "stream": True, "max_tokens": 4096,
                   "temperature": 0.2 if temperature is None else temperature}
        res = _post(f"{NVIDIA_URL}/chat/completions", payload, "NVIDIA",
                    {"Authorization": f"Bearer {key}"})
    else:
        payload = {"model": model, "messages": messages, "stream": True}
        if temperature is not None:
            payload["options"] = {"temperature": temperature}
        res = _post(f"{ollama_url(config)}/api/chat", payload, "Ollama")

    try:
        with res:
            for line in res.iter_lines():
                if not line:
                    continue
                text = line.decode("utf-8", "replace")
                if provider == "nvidia":
                    if not text.startswith("data:"):
                        continue
                    text = text[5:].strip()
                    if text == "[DONE]":
                        break
                data = json.loads(text)
                if data.get("error"):
                    raise AIError(f"The model stopped with an error, Sir. {str(data['error'])[:200]}")
                if provider == "nvidia":
                    choices = data.get("choices") or [{}]
                    piece = (choices[0].get("delta") or {}).get("content")
                else:
                    piece = (data.get("message") or {}).get("content")
                if piece:
                    yield piece
    except (requests.RequestException, ValueError) as err:
        raise AIError("The connection to the model broke off, Sir.") from err


def ask(prompt, config, system=SYSTEM_PROMPT, provider=None, model=None, temperature=None):
    """Sends one question and returns the whole answer."""
    messages = [{"role": "system", "content": system}, {"role": "user", "content": prompt}]
    answer = clean_response("".join(stream_chat(messages, config, provider, model, temperature)))
    if not answer:
        raise AIError("The model gave an empty answer, Sir.")
    return answer


# ── System commands ─────────────────────────────────────────

# The whole sentence has to be the command. "Write a timer app" or
# "how do I open firefox from Python" must go to the AI.
_LEAD = r"(?:(?:hey |ok |okay )?jarvis,? )?(?:please |can you |could you |would you )?"
_TAIL = r"(?: for me)?(?:,? please)?(?:,? (?:sir|jarvis))?"
_OPEN = r"(?:open|launch|start)(?: up)? (?:the |my |a )?"
_COMMANDS = [
    ("browser", _OPEN + r"(?:web |internet )?(?:browser|firefox|chrome|edge|safari)"),
    ("code", _OPEN + r"(?:code|vs ?code|visual studio code)"),
    ("terminal", _OPEN + r"(?:new )?terminal(?: window)?"),
    ("stats", r"(?:(?:check|show)(?: me)? (?:the |my )?(?:cpu|ram|memory|system)(?: (?:usage|status))?"
              r"|(?:what(?:'s| is) the )?system status)"),
    ("time", r"(?:(?:tell me |do you know )?(?:what(?:'s| is)? (?:the )?(?:current )?(?:time|date|day)"
             r"(?: and (?:time|date))?(?: is it| it is)?(?: (?:now|right now|today))?)"
             r"|tell me the (?:time|date)|(?:the )?(?:time|date)"
             r"|what(?:'s| is) today(?:'s date)?)"),
    ("search", r"(?:search (?:the )?(?:web|internet|google) for|search online for|google(?: for)?) (?P<query>.+?)"),
]
_PATTERNS = [(name, re.compile(_LEAD + body + _TAIL, re.IGNORECASE)) for name, body in _COMMANDS]


def match_command(text):
    """Returns (command, query) for a system command, or (None, "")."""
    sentence = re.sub(r"\s+", " ", text.replace("\u2019", "'")).strip().strip("?!.,").strip()
    for name, pattern in _PATTERNS:
        match = pattern.fullmatch(sentence)
        if match:
            return name, (match.groupdict().get("query") or "").strip()
    return None, ""


def start_program(command):
    """Starts a program without waiting. Returns False when it is not there."""
    path = shutil.which(command[0])
    if not path:
        return False
    try:
        subprocess.Popen([path, *command[1:]], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except OSError:
        return False


def open_terminal():
    if SYSTEM == "Windows":
        if start_program(["wt"]):
            return True
        subprocess.Popen(["cmd"], creationflags=subprocess.CREATE_NEW_CONSOLE)
        return True
    if SYSTEM == "Darwin":
        return start_program(["open", "-a", "Terminal"])
    names = ["x-terminal-emulator", "ptyxis", "gnome-terminal", "konsole", "xfce4-terminal",
             "qterminal", "alacritty", "kitty", "xterm"]
    return any(start_program([name]) for name in names)


def run_command(text):
    """Runs a system command. Returns what to tell the user, or None for the AI."""
    name, query = match_command(text)
    if name == "browser":
        ok = webbrowser.open("https://www.google.com")
        return "Opening the browser, Sir." if ok else "I could not find a browser, Sir."
    if name == "search":
        ok = webbrowser.open("https://www.google.com/search?q=" + urllib.parse.quote_plus(query))
        return f"Searching the web for {query}, Sir." if ok else "I could not find a browser, Sir."
    if name == "code":
        ok = start_program(["code"])
        return "Launching Visual Studio Code, Sir." if ok else "I could not find Visual Studio Code, Sir."
    if name == "terminal":
        return "Opening a terminal window, Sir." if open_terminal() else "I could not find a terminal, Sir."
    if name == "stats":
        import psutil
        cpu = psutil.cpu_percent(interval=0.5)
        ram = psutil.virtual_memory().percent
        return f"The CPU is at {cpu:.0f} percent and memory is at {ram:.0f} percent, Sir."
    if name == "time":
        now = datetime.datetime.now()
        return f"It is currently {now:%I:%M %p} on {now:%A, %B} {now.day}, Sir."
    return None


# ── Console ─────────────────────────────────────────────────

def setup_console():
    """Makes colours and box characters work, also on Windows."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    if SYSTEM == "Windows":
        os.system("")  # switches on ANSI colours in the Windows console

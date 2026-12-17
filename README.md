<div align="center">

<img src="jarvis_icon.png" width="140" alt="J.A.R.V.I.S. logo" />

# J.A.R.V.I.S.

**A personal AI assistant that runs on your own computer**

[![Tests](https://github.com/muhammadabuzarqureshi/jarvis-ai-system/actions/workflows/tests.yml/badge.svg)](https://github.com/muhammadabuzarqureshi/jarvis-ai-system/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-00ff88)](LICENSE)

</div>

J.A.R.V.I.S. is an assistant in the style of the one from Iron Man. It uses AI models on your own
computer through [Ollama](https://ollama.com). You can use it in three ways:

| | Start | What it is |
| :--- | :--- | :--- |
| **Web app** | `jarvis` | Chat in the browser with a live preview of generated pages, and voice |
| **Terminal chat** | `jarvis chat` | Type or speak, switch models, search your own files |
| **Background** | `python jarvis.py` | Say "Jarvis" and speak, without a window |

## Install

You need Windows 10 or 11, Linux or macOS. The installers add Node.js and Ollama if they are missing,
and let you choose the AI models. They install only for you. Only Ollama on Linux asks for your password.

```bash
git clone https://github.com/muhammadabuzarqureshi/jarvis-ai-system.git
cd jarvis-ai-system
```

**Windows:** double-click `jarvis-installer\install-windows.bat`

**Linux and macOS:** `bash jarvis-installer/install.sh`

**With a window, on any system:** `python jarvis-installer/install_gui.py`

Then start it with the shortcut or the command `jarvis`, and open http://localhost:5173.
The terminal chat needs Python 3.10 or newer.

To remove it, use the Windows settings (Apps), or `bash jarvis-installer/install.sh --uninstall`.

### Models

| Model | Good for | Download | Memory |
| :--- | :--- | ---: | ---: |
| `qwen2.5-coder:1.5b` (default) | Code and short answers on any computer | 1.0 GB | 2 GB |
| `llama3:8b` | General chat | 4.7 GB | 8 GB |
| `gemma2:9b` | General chat | 5.4 GB | 8 GB |
| `deepseek-r1:14b` | Reasoning and math | 9.0 GB | 12 GB |
| `qwen2.5-coder:14b` | Larger coding jobs | 9.0 GB | 12 GB |
| `phi4` | Reasoning | 9.1 GB | 12 GB |

Every other model from the [Ollama library](https://ollama.com/library) works too: `ollama pull <name>`.
Small models make mistakes. Check important answers.

## What leaves your computer

With the default settings, your messages go only to Ollama on your own computer. There is no tracking.
These features use the internet, and only when you choose them:

| Feature | What is sent | Where |
| :--- | :--- | :--- |
| Voice button in the web app | Your speech | Google or Microsoft, by Chrome or Edge |
| `/online` in the terminal chat | Your speech, and the answers that are read aloud | Google, Microsoft |
| `/model nvidia ...` with your own API key | Your messages | NVIDIA |
| Ollama models with `cloud` in the name | Your messages | Ollama |
| "Search the web for ..." | The search words | Google, in your browser |

Voice in the terminal chat works offline. It downloads its listening model once (about 150 MB).

## Terminal chat

| Command | |
| :--- | :--- |
| `/voice` | Speak through the microphone |
| `/wake` | Say "Jarvis" at any time |
| `/model` | Show or change the model |
| `/godmode` | Ask up to three models and keep the best answer |
| `/agency` | A researcher, an engineer and a reviewer work on the task, then the reports are joined |
| `/remember <folder>` | Let Jarvis search the text files in a folder |
| `/mute`, `/online`, `/clear`, `/status`, `/help` | |

It also does a few things without the AI: "what time is it", "open the browser", "open vs code",
"open terminal", "check cpu" and "search the web for ...".

Voice needs a few more packages:

```bash
pip install -r requirements-voice.txt     # on Linux also: sudo apt install espeak-ng libportaudio2
```

After an installation, use the Python of J.A.R.V.I.S. for this: `~/.jarvis/venv/bin/pip`, or
`%LOCALAPPDATA%\JARVIS\venv\Scripts\pip` on Windows.

Settings and memory are stored in `~/.jarvis`.

## How it works

```mermaid
graph LR
    Browser["Web app (React)"] -->|localhost:5173| Server["server.mjs (Node.js)"]
    Server -->|/api/chat, /api/tags| Ollama["Ollama (127.0.0.1:11434)"]
    Chat["jarvis_chat.py"] --> Core["jarvis_core.py"]
    Voice["jarvis.py"] --> Core
    Core --> Ollama
    Core -.->|only with your key| NVIDIA["NVIDIA cloud"]
    Core --- Memory["jarvis_memory.py (SQLite)"]
```

- The server listens only on your own computer, passes on only the two calls the app needs, and refuses
  requests from other websites.
- Generated pages run in a sandbox. They cannot read the app or use the AI.
- "AUTO" in the web app lets a small model sort the question (code, problem or chat) and then picks the
  best installed model for it.

## Development

```bash
cd jarvis-web
npm install
npm run dev          # http://localhost:5173, with live reload
npm test && npm run lint

cd ..
pip install -r requirements.txt numpy
python -m unittest discover -s tests
python tests/fake_ollama.py        # a stand-in, to work without Ollama
```

The tests run on Windows, Linux and macOS. They also run the installers on clean machines and ask a small
real model a question.

### Build files to share

```bash
python build_release.py            # dist/release/Jarvis-2.1.0.zip and .tar.gz
python build_release.py --gui      # also one installer program for this system
python package_for_windows.py      # the terminal chat with its own Python, for Windows
```

Your settings and keys are never part of these files.

## License

[MIT](LICENSE). Made by [Muhammad Abuzar Qureshi](https://github.com/muhammadabuzarqureshi).

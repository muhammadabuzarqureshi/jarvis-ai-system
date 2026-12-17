#!/usr/bin/env python3
"""Window for the J.A.R.V.I.S. installer (Windows, Linux, macOS).

    python install_gui.py

It only collects the choices. The work is done by install-windows.ps1 or
install.sh, so there is one installer per system to maintain.
Needs Python 3.10+ with tkinter, and no other packages.
"""

import os
import platform
import queue
import re
import signal
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from tkinter import scrolledtext, ttk

HERE = Path(__file__).resolve().parent
WINDOWS = platform.system() == "Windows"
STEPS = ["Node.js", "Ollama AI engine", "AI models", "Web app", "Terminal chat", "Shortcuts"]

BG, BG2, FIELD = "#0a0f1a", "#0d1b2a", "#060c14"
CYAN, GREEN, YELLOW, RED = "#00d4ff", "#00ff88", "#ffd700", "#ff4466"
TEXT, DIM = "#c8d8e8", "#7c93b0"
FONT = {"Windows": "Consolas", "Darwin": "Menlo"}.get(platform.system(), "DejaVu Sans Mono")

MODEL_NAME = re.compile(r"[A-Za-z0-9][\w.:/-]*")


def read_models(path=HERE / "models.txt"):
    """Returns [(name, description, size)] from the list all installers share."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return [tuple(line.split("|")) for line in lines if line.strip()]


def split_custom(text):
    """Returns (valid names, invalid names) from the free text field."""
    names = text.replace(",", " ").split()
    return ([n for n in names if MODEL_NAME.fullmatch(n)], [n for n in names if not MODEL_NAME.fullmatch(n)])


def install_command(models, with_ollama=True):
    """The command that installs without asking questions."""
    chosen = " ".join(models) or "none"
    if WINDOWS:
        command = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                   str(HERE / "install-windows.ps1"), "-Yes", "-Models", chosen]
        return command if with_ollama else [*command, "-NoOllama"]
    command = ["bash", str(HERE / "install.sh"), "--yes", "--models", chosen]
    return command if with_ollama else [*command, "--no-ollama"]


def start_command():
    if WINDOWS:
        return ["cmd", "/c", str(Path(os.environ["LOCALAPPDATA"], "JARVIS", "jarvis.bat"))]
    return [str(Path.home() / ".jarvis" / "start-jarvis.sh")]


def clean_line(line):
    """Removes colours and the moving parts of progress bars."""
    line = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", line)
    return line.rstrip().rsplit("\r", 1)[-1].rstrip()


class Installer(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("J.A.R.V.I.S. Installer")
        self.configure(bg=BG)
        self.minsize(780, 560)
        self.events = queue.Queue()   # the worker thread must not touch the window itself
        self.process = None
        self.models = {}
        self.protocol("WM_DELETE_WINDOW", self.close)
        self._set_icon()
        self._build()
        self.after(100, self._read_events)

    def _set_icon(self):
        for folder in (HERE, HERE.parent):
            try:
                if WINDOWS:
                    self.iconbitmap(str(folder / "jarvis_icon.ico"))
                else:
                    self._icon = tk.PhotoImage(file=str(folder / "jarvis_icon.png"))
                    self.iconphoto(True, self._icon)
                return
            except tk.TclError:
                continue

    # ── Window ──────────────────────────────────────────────

    def _label(self, parent, text, size=10, color=TEXT, bold=False):
        return tk.Label(parent, text=text, font=(FONT, size, "bold" if bold else "normal"), bg=parent["bg"], fg=color)

    def _build(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure("TNotebook.Tab", background=BG2, foreground=TEXT, padding=[12, 6], font=(FONT, 10))
        style.map("TNotebook.Tab", background=[("selected", BG)], foreground=[("selected", CYAN)])
        style.configure("TProgressbar", troughcolor=BG2, background=CYAN, bordercolor=BG2, thickness=8)

        self._label(self, "J.A.R.V.I.S.", 28, CYAN, True).pack(pady=(14, 0))
        self._label(self, "Personal AI assistant on your own computer", 10, DIM).pack(pady=(0, 12))

        buttons = tk.Frame(self, bg=BG)
        buttons.pack(side="bottom", fill="x", padx=24, pady=(0, 16))
        self.main_button = tk.Button(buttons, text="INSTALL", font=(FONT, 12, "bold"), bg=CYAN, fg=BG,
                                     relief="flat", padx=24, pady=8, command=self.install)
        self.main_button.pack(side="left")
        tk.Button(buttons, text="Close", font=(FONT, 10), bg=BG2, fg=TEXT, relief="flat", padx=14, pady=8,
                  command=self.close).pack(side="right")

        bottom = tk.Frame(self, bg=BG)
        bottom.pack(side="bottom", fill="x", padx=24, pady=10)
        self.progress = ttk.Progressbar(bottom, maximum=len(STEPS))
        self.progress.pack(fill="x", pady=(0, 6))
        self.status = self._label(bottom, "Choose your models, then click INSTALL.", 10, DIM)
        self.status.pack(anchor="w")

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=24)
        left = tk.Frame(body, bg=BG)
        left.pack(side="left", fill="y", padx=(0, 18))
        self.step_labels = []
        for number, step in enumerate(STEPS, 1):
            label = self._label(left, f"   {number}. {step}", 10, DIM)
            label.pack(anchor="w", pady=4)
            self.step_labels.append(label)

        self.tabs = ttk.Notebook(body)
        self.tabs.pack(side="left", fill="both", expand=True)
        self._build_models()
        self.log = scrolledtext.ScrolledText(self.tabs, bg=FIELD, fg=TEXT, font=(FONT, 9), relief="flat",
                                             state="disabled", wrap="word")
        self.tabs.add(self.log, text="Log")

    def _build_models(self):
        tab = tk.Frame(self.tabs, bg=BG, padx=10, pady=10)
        self.tabs.add(tab, text="AI models")
        box = tk.Frame(tab, bg=FIELD)
        box.pack(fill="both", expand=True)
        for index, (name, text, size) in enumerate(read_models()):
            chosen = tk.BooleanVar(value=index == 0)
            self.models[name] = chosen
            tk.Checkbutton(box, text=f" {text}, {size}", variable=chosen, font=(FONT, 10), bg=FIELD, fg=TEXT,
                           selectcolor=BG2, activebackground=FIELD, activeforeground=CYAN,
                           anchor="w").pack(fill="x", padx=10, pady=4)
        row = tk.Frame(tab, bg=BG)
        row.pack(fill="x", pady=(10, 0))
        self._label(row, "Other Ollama models:", 10, DIM).pack(side="left")
        self.custom = tk.Entry(row, font=(FONT, 10), bg=FIELD, fg=CYAN, insertbackground=CYAN, relief="flat")
        self.custom.pack(side="left", fill="x", expand=True, ipady=4, padx=8)
        tk.Button(row, text="Select all", font=(FONT, 9), bg=BG2, fg=CYAN, relief="flat",
                  command=self.toggle_all).pack(side="right")

    def toggle_all(self):
        new = not all(v.get() for v in self.models.values())
        for value in self.models.values():
            value.set(new)

    # ── Installing ──────────────────────────────────────────

    def install(self):
        custom, wrong = split_custom(self.custom.get())
        if wrong:
            return self.set_status(f"This is not a model name: {wrong[0]}", RED)
        names = list(dict.fromkeys([name for name, chosen in self.models.items() if chosen.get()] + custom))
        self.tabs.select(self.log)
        self.main_button.configure(state="disabled", text="INSTALLING...")
        self.set_step(0)
        self.set_status("Starting...")
        threading.Thread(target=self._run, args=(install_command(names),), daemon=True).start()
        return None

    def _run(self, command):
        options = {"creationflags": subprocess.CREATE_NO_WINDOW} if WINDOWS else {"start_new_session": True}
        try:
            self.process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                            stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                            errors="replace", **options)
            for line in self.process.stdout:
                self.events.put(("line", clean_line(line)))
            self.events.put(("done", self.process.wait()))
        except OSError as err:
            self.events.put(("line", f"X {err}"))
            self.events.put(("done", 1))

    def _read_events(self):
        for _ in range(200):
            try:
                kind, value = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == "line":
                self.show_line(value)
            else:
                self.finish(value == 0)
        self.after(100, self._read_events)

    def show_line(self, line):
        match = re.match(r"\[(\d)/\d\] (.+)", line)
        if match:
            self.set_step(int(match[1]))
            self.set_status(match[2])
        elif line.strip().startswith("X "):
            self.set_status(line.strip()[2:].strip(), RED)
        self.log.configure(state="normal")
        self.log.insert("end", line + "\n")
        self.log.configure(state="disabled")
        self.log.see("end")

    def set_status(self, text, color=TEXT):
        self.status.configure(text=text, fg=color)

    def set_step(self, current):
        """Steps before `current` are done. Step numbers start at 1."""
        for number, (label, step) in enumerate(zip(self.step_labels, STEPS), 1):
            mark, color = (" ", DIM) if number > current else (">", YELLOW) if number == current else ("✓", GREEN)
            label.configure(text=f" {mark} {number}. {step}", fg=color)
        self.progress["value"] = max(current - 1, 0)

    def finish(self, success):
        self.process = None
        if success:
            self.set_step(len(STEPS) + 1)
            self.set_status("Ready, Sir. Start it here, or later from the shortcut.", GREEN)
            self.main_button.configure(state="normal", text="START J.A.R.V.I.S.", bg=GREEN, command=self.start)
        else:
            if self.status["fg"] != RED:
                self.set_status("The installation stopped. The log shows why.", RED)
            self.main_button.configure(state="normal", text="TRY AGAIN")

    def start(self):
        # The server opens the browser itself as soon as it is ready.
        options = {"creationflags": subprocess.CREATE_NEW_CONSOLE} if WINDOWS else {"start_new_session": True}
        try:
            subprocess.Popen(start_command(), **options)
        except OSError as err:
            return self.set_status(f"Could not start: {err}", RED)
        return self.destroy()

    def close(self):
        if self.process:
            if WINDOWS:
                subprocess.run(["taskkill", "/t", "/f", "/pid", str(self.process.pid)], check=False,
                               capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
            else:
                os.killpg(self.process.pid, signal.SIGTERM)
        self.destroy()


if __name__ == "__main__":
    Installer().mainloop()

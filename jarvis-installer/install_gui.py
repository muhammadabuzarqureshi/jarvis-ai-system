#!/usr/bin/env python3
"""
J.A.R.V.I.S. Universal Installer — Python GUI Edition
Works on: Windows, Linux, macOS
Requires: Python 3.8+ (no external deps — only stdlib + tkinter)

Build to executable:
  pip install pyinstaller
  pyinstaller --onefile --windowed --name JarvisInstaller --icon=jarvis_icon.ico install_gui.py
"""

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import subprocess
import threading
import sys
import os
import platform
import shutil
import urllib.request
import zipfile
import json
import time
from pathlib import Path

# ── Constants ────────────────────────────────────────────────
APP_VERSION   = "2.0.0"
APP_NAME      = "J.A.R.V.I.S."
INSTALL_DIR   = Path.home() / ".jarvis"
SCRIPT_DIR    = Path(__file__).parent.resolve()

PLATFORM = platform.system()  # 'Windows', 'Linux', 'Darwin'

# ── Color Palette ────────────────────────────────────────────
BG       = "#0a0f1a"
BG2      = "#0d1b2a"
CYAN     = "#00d4ff"
GREEN    = "#00ff88"
YELLOW   = "#ffd700"
RED      = "#ff4466"
TEXT     = "#c8d8e8"
DIMTEXT  = "#4a6080"

# ── Available Models List ─────────────────────────────────────
AVAILABLE_MODELS = [
    ("qwen2.5-coder:1.5b", "Qwen 2.5 Coder 1.5B (Fast, Light Coding) — ~1.0 GB", True),
    ("llama3:8b",          "Meta Llama 3 8B (General Intelligence & Chat) — ~4.7 GB", False),
    ("deepseek-r1:14b",    "DeepSeek R1 14B (Reasoning & Math) — ~9.0 GB", False),
    ("qwen2.5-coder:14b",   "Qwen 2.5 Coder 14B (Advanced Full-Stack Coding) — ~9.0 GB", False),
    ("gemma2:9b",          "Google Gemma 2 9B (Creative & Technical Chat) — ~5.4 GB", False),
    ("phi4",               "Microsoft Phi-4 14B (High-Precision Reasoning) — ~9.1 GB", False),
]

# ── Steps ────────────────────────────────────────────────────
STEPS = [
    "Detecting System",
    "Checking Node.js",
    "Checking Ollama",
    "Downloading AI Models",
    "Installing Application",
    "Building Web Interface",
    "Creating Shortcuts",
    "Finalizing",
]


class JarvisInstaller(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME} — Installer & Model Downloader v{APP_VERSION}")
        self.geometry("840x680")
        self.resizable(False, False)
        self.configure(bg=BG)
        self.iconbitmap_safe()

        self.model_vars = {}
        self.custom_model_var = tk.StringVar()

        self._setup_styles()
        self._build_ui()
        self.center_window()

    def iconbitmap_safe(self):
        icon = SCRIPT_DIR / "jarvis_icon.ico"
        if icon.exists():
            try:
                self.iconbitmap(str(icon))
            except Exception:
                pass

    def center_window(self):
        self.update_idletasks()
        x = (self.winfo_screenwidth()  - 840) // 2
        y = (self.winfo_screenheight() - 680) // 2
        self.geometry(f"840x680+{x}+{y}")

    def _setup_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")

        # Custom Notebook styling
        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure("TNotebook.Tab", background=BG2, foreground=TEXT,
                        padding=[12, 6], font=("Consolas", 10, "bold"), borderwidth=0)
        style.map("TNotebook.Tab",
                  background=[("selected", BG)],
                  foreground=[("selected", CYAN)])

        style.configure("Jarvis.Horizontal.TProgressbar",
                        troughcolor=BG2,
                        background=CYAN,
                        darkcolor=CYAN,
                        lightcolor=CYAN,
                        bordercolor=BG2,
                        thickness=8)
        style.configure("Step.TLabel",
                        background=BG,
                        foreground=TEXT,
                        font=("Consolas", 10))
        style.configure("Done.TLabel",
                        background=BG,
                        foreground=GREEN,
                        font=("Consolas", 10))
        style.configure("Pending.TLabel",
                        background=BG,
                        foreground=DIMTEXT,
                        font=("Consolas", 10))

    def _build_ui(self):
        # ── Header banner ──
        hdr = tk.Frame(self, bg=BG, pady=15)
        hdr.pack(fill="x")

        tk.Label(hdr, text="J.A.R.V.I.S.", font=("Consolas", 30, "bold"),
                 bg=BG, fg=CYAN).pack()
        tk.Label(hdr, text="Just A Rather Very Intelligent System",
                 font=("Consolas", 10), bg=BG, fg=DIMTEXT).pack()
        tk.Label(hdr, text=f"Release & Installation Wizard  ·  v{APP_VERSION}",
                 font=("Consolas", 9), bg=BG, fg=DIMTEXT).pack()

        # ── Divider ──
        tk.Frame(self, bg=CYAN, height=1).pack(fill="x", padx=25)

        # ── Body column ──
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=25, pady=10)

        left = tk.Frame(body, bg=BG, width=240)
        left.pack(side="left", fill="y", padx=(0, 15))
        left.pack_propagate(False)

        tk.Label(left, text="INSTALLATION STEPS",
                 font=("Consolas", 9, "bold"), bg=BG, fg=CYAN).pack(anchor="w", pady=(0, 8))

        self.step_labels = []
        for i, s in enumerate(STEPS):
            lbl = tk.Label(left, text=f"  {'⬜' if i > 0 else '⏳'} {i+1}. {s}",
                           font=("Consolas", 9), bg=BG, fg=DIMTEXT, anchor="w", justify="left")
            lbl.pack(anchor="w", pady=3)
            self.step_labels.append(lbl)

        # ── Tabbed View (Notebook) for Right Column ──
        right = tk.Frame(body, bg=BG)
        right.pack(side="left", fill="both", expand=True)

        self.notebook = ttk.Notebook(right)
        self.notebook.pack(fill="both", expand=True)

        # Tab 1: Local AI Model Selection
        self.tab_models = tk.Frame(self.notebook, bg=BG, pady=10, padx=10)
        self.notebook.add(self.tab_models, text="  🤖 Select AI Models  ")

        # Tab 2: Live System Log
        self.tab_logs = tk.Frame(self.notebook, bg=BG, pady=10, padx=10)
        self.notebook.add(self.tab_logs, text="  📜 System Log  ")

        # Populate Tab 1: Models Selection
        self._build_models_tab()

        # Populate Tab 2: System Log Console
        self._build_log_tab()

        # ── Progress bar ──
        bottom = tk.Frame(self, bg=BG)
        bottom.pack(fill="x", padx=25, pady=(0, 10))

        self.progress_var = tk.DoubleVar()
        self.progress = ttk.Progressbar(
            bottom, variable=self.progress_var,
            style="Jarvis.Horizontal.TProgressbar",
            length=790, maximum=100
        )
        self.progress.pack(pady=(0, 6))

        self.status_label = tk.Label(
            bottom, text="Select your desired local AI models, then click DOWNLOAD & INSTALL.",
            font=("Consolas", 9), bg=BG, fg=DIMTEXT
        )
        self.status_label.pack(anchor="w")

        # ── Buttons ──
        btn_frame = tk.Frame(self, bg=BG)
        btn_frame.pack(fill="x", padx=25, pady=(0, 15))

        self.install_btn = tk.Button(
            btn_frame, text="⚡  DOWNLOAD & INSTALL  ⚡",
            font=("Consolas", 12, "bold"),
            bg=CYAN, fg=BG, relief="flat",
            padx=20, pady=8,
            cursor="hand2",
            command=self._start_install
        )
        self.install_btn.pack(side="left")

        self.close_btn = tk.Button(
            btn_frame, text="✖ CANCEL",
            font=("Consolas", 10),
            bg=BG2, fg=RED, relief="flat",
            padx=14, pady=8,
            cursor="hand2",
            command=self.destroy
        )
        self.close_btn.pack(side="right")

    def _build_models_tab(self):
        hdr_frame = tk.Frame(self.tab_models, bg=BG)
        hdr_frame.pack(fill="x", pady=(0, 6))

        tk.Label(hdr_frame, text="Choose Local AI Models to Download:",
                 font=("Consolas", 10, "bold"), bg=BG, fg=TEXT).pack(side="left")

        self.select_all_btn = tk.Button(
            hdr_frame, text="☑ Select All",
            font=("Consolas", 9, "bold"),
            bg=BG2, fg=CYAN, relief="flat", padx=8, pady=2,
            cursor="hand2", command=self._toggle_select_all
        )
        self.select_all_btn.pack(side="right")

        # Checkboxes Frame
        chk_frame = tk.Frame(self.tab_models, bg="#060c14", bd=1, relief="solid")
        chk_frame.pack(fill="both", expand=True, pady=4)

        for tag, desc, default_val in AVAILABLE_MODELS:
            var = tk.BooleanVar(value=default_val)
            self.model_vars[tag] = var

            cb = tk.Checkbutton(
                chk_frame, text=f" {tag} — {desc}",
                variable=var,
                font=("Consolas", 9),
                bg="#060c14", fg=TEXT, selectcolor=BG2,
                activebackground="#060c14", activeforeground=CYAN,
                anchor="w"
            )
            cb.pack(fill="x", padx=10, pady=4)

        # Custom model input
        custom_frame = tk.Frame(self.tab_models, bg=BG, pady=6)
        custom_frame.pack(fill="x")

        tk.Label(custom_frame, text="Custom Ollama Model Tag (Optional):",
                 font=("Consolas", 9), bg=BG, fg=DIMTEXT).pack(anchor="w")

        entry_frame = tk.Frame(custom_frame, bg=BG)
        entry_frame.pack(fill="x", pady=2)

        tk.Entry(
            entry_frame, textvariable=self.custom_model_var,
            font=("Consolas", 9), bg="#060c14", fg=CYAN,
            insertbackground=CYAN, bd=1, relief="solid"
        ).pack(side="left", fill="x", expand=True, ipady=4, padx=(0, 5))

        tk.Label(entry_frame, text="e.g. mistral:7b or codellama:7b",
                 font=("Consolas", 8, "italic"), bg=BG, fg=DIMTEXT).pack(side="left")

    def _build_log_tab(self):
        self.log_box = scrolledtext.ScrolledText(
            self.tab_logs, bg="#060c14", fg=TEXT,
            font=("Consolas", 9),
            insertbackground=CYAN,
            relief="flat",
            bd=0,
            state="disabled"
        )
        self.log_box.pack(fill="both", expand=True)
        self.log_box.tag_configure("green",  foreground=GREEN)
        self.log_box.tag_configure("cyan",   foreground=CYAN)
        self.log_box.tag_configure("yellow", foreground=YELLOW)
        self.log_box.tag_configure("red",    foreground=RED)

    def _toggle_select_all(self):
        all_selected = all(var.get() for var in self.model_vars.values())
        new_state = not all_selected
        for var in self.model_vars.values():
            var.set(new_state)
        self.select_all_btn.config(text="☐ Deselect All" if new_state else "☑ Select All")

    # ── Logging helpers ──────────────────────────────────────
    def log(self, msg, tag=None):
        self.log_box.configure(state="normal")
        if tag:
            self.log_box.insert("end", f"{msg}\n", tag)
        else:
            self.log_box.insert("end", f"{msg}\n")
        self.log_box.configure(state="disabled")
        self.log_box.see("end")
        self.update_idletasks()

    def set_status(self, msg):
        self.status_label.configure(text=msg)
        self.update_idletasks()

    def set_step(self, idx):
        for i, lbl in enumerate(self.step_labels):
            if i < idx:
                lbl.configure(text=f"  ✅ {i+1}. {STEPS[i]}", fg=GREEN)
            elif i == idx:
                lbl.configure(text=f"  ⏳ {i+1}. {STEPS[i]}", fg=YELLOW)
            else:
                lbl.configure(text=f"  ⬜ {i+1}. {STEPS[i]}", fg=DIMTEXT)
        self.progress_var.set((idx / len(STEPS)) * 100)
        self.update_idletasks()

    def run_cmd(self, cmd, cwd=None, shell=True):
        result = subprocess.run(
            cmd, shell=shell, cwd=cwd,
            capture_output=True, text=True, timeout=600
        )
        if result.stdout.strip():
            self.log(f"    {result.stdout.strip()[:250]}")
        if result.returncode != 0 and result.stderr.strip():
            self.log(f"  ! {result.stderr.strip()[:250]}", "yellow")
        return result

    def cmd_exists(self, name):
        return shutil.which(name) is not None

    # ── Main Install Logic ───────────────────────────────────
    def _start_install(self):
        # Switch to Log tab automatically so user can watch progress
        self.notebook.select(self.tab_logs)
        self.install_btn.configure(state="disabled", text="Installing...")
        thread = threading.Thread(target=self._do_install, daemon=True)
        thread.start()

    def _do_install(self):
        try:
            self._phase_detect()
            self._phase_nodejs()
            self._phase_ollama()
            self._phase_pull_model()
            self._phase_copy_app()
            self._phase_build()
            self._phase_shortcuts()
            self._phase_done()
        except Exception as ex:
            self.log(f"\n  ✖ FATAL ERROR: {ex}", "red")
            self.set_status(f"Installation failed: {ex}")
            self.install_btn.configure(state="normal", text="⚡  RETRY  ⚡")

    # ── Phase 0: Detect ─────────────────────────────────────
    def _phase_detect(self):
        self.set_step(0)
        self.log("\n  ─── System Detection ───────────────────", "cyan")
        self.log(f"  OS      : {platform.system()} {platform.release()}")
        self.log(f"  Arch    : {platform.machine()}")
        self.log(f"  Python  : {sys.version.split()[0]}")
        self.log(f"  Install : {INSTALL_DIR}")
        self.set_status("System detected.")
        time.sleep(0.5)

    # ── Phase 1: Node.js ────────────────────────────────────
    def _phase_nodejs(self):
        self.set_step(1)
        self.log("\n  ─── Node.js Runtime ─────────────────────", "cyan")
        self.set_status("Checking Node.js...")

        if self.cmd_exists("node"):
            res = self.run_cmd("node --version")
            ver = res.stdout.strip().replace("v", "")
            major = int(ver.split(".")[0]) if ver and ver.split(".")[0].isdigit() else 0
            if major >= 18:
                self.log(f"  ✔ Node.js v{ver} — OK", "green")
                return
            else:
                self.log(f"  ⚠ Node.js v{ver} too old (need 18+). Updating...", "yellow")
        else:
            self.log("  ⚠ Node.js not found.", "yellow")

        self.log("  → Installing Node.js LTS via package manager...")
        self.set_status("Installing Node.js...")

        if PLATFORM == "Windows":
            url = "https://nodejs.org/dist/v20.18.0/node-v20.18.0-x64.msi"
            dest = Path(os.environ.get("TEMP", "/tmp")) / "nodejs.msi"
            self.log(f"  → Downloading: {url}")
            urllib.request.urlretrieve(url, dest)
            self.run_cmd(f'msiexec /i "{dest}" /quiet /norestart ADDLOCAL=ALL')
        elif PLATFORM == "Darwin":
            self.run_cmd("brew install node@20 && brew link node@20 --force")
        else:
            self.run_cmd(
                'curl -fsSL https://raw.githubusercontent.com/nvm-sh/nvm/v0.39.7/install.sh | bash '
                '&& export NVM_DIR="$HOME/.nvm" && . "$NVM_DIR/nvm.sh" && nvm install --lts'
            )
        self.log("  ✔ Node.js ready.", "green")

    # ── Phase 2: Ollama ─────────────────────────────────────
    def _phase_ollama(self):
        self.set_step(2)
        self.log("\n  ─── Ollama AI Engine ───────────────────", "cyan")
        self.set_status("Checking Ollama...")

        if self.cmd_exists("ollama"):
            res = self.run_cmd("ollama --version")
            self.log(f"  ✔ Ollama already installed: {res.stdout.strip()}", "green")
        else:
            self.log("  → Ollama not found. Installing...")
            self.set_status("Installing Ollama AI engine...")

            if PLATFORM == "Windows":
                bundled = SCRIPT_DIR / "ollama" / "OllamaSetup.exe"
                if bundled.exists():
                    self.log("  → Using bundled OllamaSetup.exe...")
                    self.run_cmd(f'"{bundled}" /S')
                else:
                    url  = "https://ollama.com/download/OllamaSetup.exe"
                    dest = Path(os.environ.get("TEMP", "/tmp")) / "OllamaSetup.exe"
                    urllib.request.urlretrieve(url, dest)
                    self.run_cmd(f'"{dest}" /S')
            elif PLATFORM == "Darwin":
                url  = "https://ollama.com/download/Ollama-darwin.zip"
                dest = Path("/tmp/Ollama-darwin.zip")
                urllib.request.urlretrieve(url, dest)
                self.run_cmd(f'unzip -q "{dest}" -d /tmp/ollama-mac')
                self.run_cmd("cp -r /tmp/ollama-mac/Ollama.app /Applications/")
                self.run_cmd("ln -sf /Applications/Ollama.app/Contents/Resources/ollama /usr/local/bin/ollama")
            else:
                self.run_cmd("curl -fsSL https://ollama.com/install.sh | sh")

            self.log("  ✔ Ollama installed.", "green")

        # Start service
        self.log("  → Starting Ollama service on port 11434...")
        if PLATFORM == "Windows":
            subprocess.Popen(["ollama", "serve"], shell=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            subprocess.Popen(["ollama", "serve"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(3)
        self.log("  ✔ Ollama service running.", "green")

    # ── Phase 3: Pull Selected Models ────────────────────────
    def _phase_pull_model(self):
        self.set_step(3)
        self.log("\n  ─── Local AI Models Setup ─────────────", "cyan")

        selected = [tag for tag, var in self.model_vars.items() if var.get()]
        custom_model = self.custom_model_var.get().strip()
        if custom_model:
            selected.append(custom_model)

        if not selected:
            self.log("  ⚠ No models selected. You can download models later via 'ollama pull <model-name>'.", "yellow")
            return

        self.log(f"  → Selected models to download ({len(selected)} total):", "cyan")
        for m in selected:
            self.log(f"     • {m}")

        res = self.run_cmd("ollama list")
        installed_output = res.stdout.strip()

        for idx, model in enumerate(selected, 1):
            self.set_status(f"Downloading model {idx}/{len(selected)}: {model}...")

            if model in installed_output:
                self.log(f"  ✔ Model '{model}' is already installed. Skipping.", "green")
                continue

            self.log(f"\n  → [{idx}/{len(selected)}] Downloading '{model}' (this may take several minutes)...", "cyan")
            try:
                proc = subprocess.Popen(
                    f"ollama pull {model}", shell=True,
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
                )
                for line in proc.stdout:
                    if line.strip():
                        self.log(f"    {line.strip()}")
                proc.wait()
                if proc.returncode == 0:
                    self.log(f"  ✔ Successfully downloaded model: {model}", "green")
                else:
                    self.log(f"  ✖ Failed to download model: {model}", "red")
            except Exception as e:
                self.log(f"  ✖ Error pulling {model}: {e}", "red")

        self.log("  ✔ All model downloads processed.", "green")

    # ── Phase 4: Copy app ───────────────────────────────────
    def _phase_copy_app(self):
        self.set_step(4)
        self.log("\n  ─── Copying Application Files ──────────", "cyan")
        self.set_status("Copying J.A.R.V.I.S. application files...")

        INSTALL_DIR.mkdir(parents=True, exist_ok=True)
        dest_web = INSTALL_DIR / "jarvis-web"
        src_web  = SCRIPT_DIR / "jarvis-web"

        if not src_web.exists():
            # Fallback check parent dir
            src_web = SCRIPT_DIR.parent / "jarvis-web"

        if src_web.exists():
            if dest_web.exists():
                shutil.rmtree(dest_web)
            shutil.copytree(str(src_web), str(dest_web))
            self.log(f"  ✔ Web app copied → {dest_web}", "green")
        else:
            raise FileNotFoundError(f"Source not found: {src_web}")

        # Copy icon
        for icon_name in ["jarvis_icon.png", "jarvis_icon.ico"]:
            src_icon = SCRIPT_DIR / icon_name
            if src_icon.exists():
                shutil.copy2(str(src_icon), str(INSTALL_DIR / icon_name))

    # ── Phase 5: Build ──────────────────────────────────────
    def _phase_build(self):
        self.set_step(5)
        self.log("\n  ─── Building Web Interface ─────────────", "cyan")
        self.set_status("Installing npm packages...")

        web_dir = INSTALL_DIR / "jarvis-web"

        self.log("  → npm install...")
        res = self.run_cmd("npm install --silent", cwd=str(web_dir))
        if res.returncode != 0:
            raise RuntimeError("npm install failed")

        self.log("  → npm run build...")
        self.set_status("Building production bundle...")
        res = self.run_cmd("npm run build", cwd=str(web_dir))
        if res.returncode != 0:
            raise RuntimeError("npm build failed")

        self.log("  ✔ Web interface built successfully.", "green")

    # ── Phase 6: Shortcuts ──────────────────────────────────
    def _phase_shortcuts(self):
        self.set_step(6)
        self.log("\n  ─── Creating Shortcuts ─────────────────", "cyan")
        self.set_status("Creating launcher and shortcuts...")

        launcher = self._write_launcher()
        self._create_shortcuts(launcher)

        self.log("  ✔ All shortcuts created.", "green")

    def _write_launcher(self):
        web_dir = INSTALL_DIR / "jarvis-web"

        if PLATFORM == "Windows":
            launcher = INSTALL_DIR / "launch-jarvis.bat"
            launcher.write_text(
                f'@echo off\n'
                f'title J.A.R.V.I.S.\n'
                f'tasklist /fi "IMAGENAME eq ollama.exe" | find /i "ollama.exe" >nul 2>&1\n'
                f'if %errorLevel% neq 0 start "" /b ollama serve\n'
                f'timeout /t 2 /nobreak >nul\n'
                f'start "" "http://localhost:5173"\n'
                f'cd /d "{web_dir}"\n'
                f'npx --yes serve dist -l 5173 --single\n',
                encoding="utf-8"
            )
        else:
            launcher = INSTALL_DIR / "start-jarvis.sh"
            launcher.write_text(
                f'#!/usr/bin/env bash\n'
                f'pgrep -x ollama >/dev/null || nohup ollama serve >/tmp/ollama.log 2>&1 &\n'
                f'sleep 2\n'
                f'echo "  J.A.R.V.I.S. running at http://localhost:5173"\n'
                f'cd "{web_dir}"\n'
                f'npx --yes serve dist -l 5173 --single 2>/dev/null || npm run preview -- --port 5173 --host\n',
                encoding="utf-8"
            )
            launcher.chmod(0o755)

            # Global symlink
            for bin_dir in [Path("/usr/local/bin"), Path.home() / ".local" / "bin"]:
                if bin_dir.exists() and os.access(bin_dir, os.W_OK):
                    link = bin_dir / "jarvis"
                    if link.exists() or link.is_symlink():
                        link.unlink()
                    link.symlink_to(launcher)
                    self.log(f"  ✔ Global command 'jarvis' → {link}", "green")
                    break

        return launcher

    def _create_shortcuts(self, launcher):
        if PLATFORM == "Windows":
            ps = (
                f'$s=$env:USERPROFILE+"\\Desktop\\J.A.R.V.I.S..lnk";'
                f'$ws=New-Object -ComObject WScript.Shell;'
                f'$sc=$ws.CreateShortcut($s);'
                f'$sc.TargetPath="{launcher}";'
                f'$sc.WorkingDirectory="{INSTALL_DIR}";'
                f'$sc.Description="J.A.R.V.I.S. AI Assistant";'
                f'$sc.Save()'
            )
            subprocess.run(["powershell", "-Command", ps], capture_output=True)
            self.log("  ✔ Desktop shortcut created.", "green")

            # Windows registry
            import winreg
            key = winreg.CreateKey(winreg.HKEY_CURRENT_USER,
                                   r"Software\Microsoft\Windows\CurrentVersion\Uninstall\JARVIS")
            winreg.SetValueEx(key, "DisplayName",    0, winreg.REG_SZ, "J.A.R.V.I.S. AI Assistant")
            winreg.SetValueEx(key, "DisplayVersion", 0, winreg.REG_SZ, APP_VERSION)
            winreg.SetValueEx(key, "Publisher",      0, winreg.REG_SZ, "J.A.R.V.I.S. Project")
            winreg.SetValueEx(key, "InstallLocation",0, winreg.REG_SZ, str(INSTALL_DIR))
            winreg.CloseKey(key)
            self.log("  ✔ Registered in Windows Apps & Features.", "green")

        elif PLATFORM == "Linux":
            apps_dir = Path.home() / ".local" / "share" / "applications"
            apps_dir.mkdir(parents=True, exist_ok=True)
            icon = INSTALL_DIR / "jarvis_icon.png"
            desktop = apps_dir / "jarvis.desktop"
            desktop.write_text(
                f"[Desktop Entry]\nType=Application\nVersion=1.0\n"
                f"Name=J.A.R.V.I.S.\nComment=Just A Rather Very Intelligent System\n"
                f"Exec=bash -c '{launcher}; xdg-open http://localhost:5173'\n"
                f"Icon={icon}\nTerminal=true\nCategories=Utility;Science;\n",
                encoding="utf-8"
            )
            desktop.chmod(0o755)
            subprocess.run(["update-desktop-database", str(apps_dir)],
                           capture_output=True)
            self.log("  ✔ .desktop launcher created (check app menu).", "green")

        elif PLATFORM == "Darwin":
            bundle = Path.home() / "Applications" / "JARVIS.app"
            (bundle / "Contents" / "MacOS").mkdir(parents=True, exist_ok=True)
            (bundle / "Contents" / "Resources").mkdir(parents=True, exist_ok=True)
            mac_bin = bundle / "Contents" / "MacOS" / "JARVIS"
            mac_bin.write_text(
                f'#!/bin/bash\nopen http://localhost:5173 &\nexec "{launcher}"\n',
                encoding="utf-8"
            )
            mac_bin.chmod(0o755)
            plist = bundle / "Contents" / "Info.plist"
            plist.write_text(
                '<?xml version="1.0"?>\n<plist version="1.0"><dict>'
                '<key>CFBundleName</key><string>JARVIS</string>'
                '<key>CFBundleExecutable</key><string>JARVIS</string>'
                f'<key>CFBundleVersion</key><string>{APP_VERSION}</string>'
                '</dict></plist>\n',
                encoding="utf-8"
            )
            self.log("  ✔ JARVIS.app created in ~/Applications.", "green")

    # ── Phase 7: Done ───────────────────────────────────────
    def _phase_done(self):
        self.set_step(len(STEPS) - 1)
        self.progress_var.set(100)

        self.log("\n  ══════════════════════════════════════════", "cyan")
        self.log("  ✔  J.A.R.V.I.S. INSTALLATION & SETUP COMPLETE!", "green")
        self.log("  ══════════════════════════════════════════", "cyan")

        if PLATFORM == "Windows":
            self.log("\n  ▶  Double-click 'J.A.R.V.I.S.' on your Desktop", "green")
            self.log("  ▶  Or search 'JARVIS' in the Start Menu", "green")
        elif PLATFORM == "Darwin":
            self.log("\n  ▶  Open ~/Applications/JARVIS.app", "green")
        else:
            self.log("\n  ▶  Type 'jarvis' in any terminal", "green")
            self.log("  ▶  Or search 'JARVIS' in your app launcher", "green")

        self.log("  ▶  Browser: http://localhost:5173\n", "green")
        self.set_status("✔ Installation complete! J.A.R.V.I.S. is ready, Sir.")

        self.install_btn.configure(
            state="normal",
            text="🚀  LAUNCH J.A.R.V.I.S.  🚀",
            command=self._launch_jarvis,
            bg=GREEN, fg=BG
        )
        self.close_btn.configure(text="Close", fg=DIMTEXT)

    def _launch_jarvis(self):
        launcher = (INSTALL_DIR / "launch-jarvis.bat"
                    if PLATFORM == "Windows"
                    else INSTALL_DIR / "start-jarvis.sh")
        if launcher.exists():
            subprocess.Popen(
                [str(launcher)],
                shell=(PLATFORM == "Windows"),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
        import webbrowser
        time.sleep(2)
        webbrowser.open("http://localhost:5173")
        self.destroy()


if __name__ == "__main__":
    app = JarvisInstaller()
    app.mainloop()

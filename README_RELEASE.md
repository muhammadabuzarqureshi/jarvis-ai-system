# 🚀 J.A.R.V.I.S. Release v2.0.0

Welcome to the **J.A.R.V.I.S. AI Assistant** release package!

This release includes an interactive installer with built-in **Local AI Model Selection** so you can pick which AI models to download and install on your system.

---

## 📦 What's Included in This Release:

1. **`install_gui.py` / `JarvisInstaller`**: Graphical installation wizard (Windows, Linux, macOS).
2. **`install.sh`**: Terminal interactive installer for Linux & macOS.
3. **`install-windows.bat`**: One-click Windows batch installer (Run as Administrator).
4. **`jarvis-web/`**: Full React + Vite Web UI.

---

## ⚡ How to Install & Download Models:

### Option A: Graphical Installer (Recommended)
1. Double-click **`install_gui.py`** (or run `python3 install_gui.py`).
2. Go to the **🤖 Select AI Models** tab.
3. Select your desired local AI models (or click **☑ Select All** to download all models):
   - **`qwen2.5-coder:1.5b`**: Fast, lightweight coding model (~1.0 GB)
   - **`llama3:8b`**: Meta Llama 3 8B (~4.7 GB)
   - **`deepseek-r1:14b`**: DeepSeek R1 reasoning & math model (~9.0 GB)
   - **`qwen2.5-coder:14b`**: Qwen 2.5 Coding 14B (~9.0 GB)
   - **`gemma2:9b`**: Google Gemma 2 9B (~5.4 GB)
   - **`phi4`**: Microsoft Phi-4 14B (~9.1 GB)
   - *(Optional)* Type custom Ollama model tags into the entry box!
4. Click **⚡ DOWNLOAD & INSTALL ⚡**.
5. Switch to the **📜 System Log** tab to monitor live download & setup progress.
6. Once complete, click **🚀 LAUNCH J.A.R.V.I.S.**!

---

### Option B: Terminal Installer (Linux / macOS)
1. Open your terminal in this directory.
2. Run:
   ```bash
   chmod +x install.sh
   ./install.sh
   ```
3. Follow the interactive prompts to choose models (press `A` for All, or specify model numbers).

---

### Option C: Windows Batch Installer
1. Right-click **`install-windows.bat`** and select **Run as Administrator**.
2. When prompted, select your desired model options (`1` to `6`, `A` for All, or `S` to skip).
3. Open the desktop shortcut **J.A.R.V.I.S.** when finished!

---

## 🌐 Launching J.A.R.V.I.S.
- **Web Interface**: `http://localhost:5173`
- **CLI Command**: `jarvis`
- **Desktop Shortcut**: Created automatically on installation.

# jarvis-ai-system
<div align="center">

  <img src="jarvis_icon.png" width="140" alt="J.A.R.V.I.S. Logo" />

  # ⚡ J.A.R.V.I.S. AI SYSTEM ⚡
  ### *Just A Rather Very Intelligent System — Next-Gen Autonomous Local AI Ecosystem*

  [![Release](https://img.shields.io/badge/Release-v2.0.0-00d4ff?style=for-the-badge&logo=github)](https://github.com/aimuhammadabuzarqureshi-cloud/jarvis-ai-system/releases)
  [![License: MIT](https://img.shields.io/badge/License-MIT-00ff88?style=for-the-badge&logo=open-source-initiative)](LICENSE)
  [![Python](https://img.shields.io/badge/Python-3.10%2B-ffd700?style=for-the-badge&logo=python&logoColor=black)](https://python.org)
  [![React](https://img.shields.io/badge/Frontend-React_18_|_Vite-61dafb?style=for-the-badge&logo=react&logoColor=black)](https://react.dev)
  [![Ollama](https://img.shields.io/badge/AI_Engine-Ollama_Local-ff4466?style=for-the-badge&logo=ollama&logoColor=white)](https://ollama.com)

  <p align="center">
    <a href="#-key-features">Key Features</a> •
    <a href="#-system-architecture">Architecture</a> •
    <a href="#-local-ai-models-matrix">Model Matrix</a> •
    <a href="#-quick-start--installation">Installation</a> •
    <a href="#-release-builder">Release Builder</a>
  </p>

  ---
</div>

## 🌌 Overview

**J.A.R.V.I.S.** is a privacy-first, ultra-fast, local AI assistant ecosystem powered by state-of-the-art Large Language Models (LLMs) via Ollama and a sleek reactive UI. Designed with Iron Man HUD aesthetic sensibilities, J.A.R.V.I.S. offers complete offline capability, zero telemetry, multi-model execution, automated environment installation, and built-in model download managers for cross-platform deployment on **Linux, Windows, and macOS**.

```
   ██╗ █████╗ ██████╗ ██╗   ██╗██╗███████╗
   ██║██╔══██╗██╔══██╗██║   ██║██║██╔════╝
   ██║███████║██████╔╝██║   ██║██║███████╗
██ ██║██╔══██║██╔══██╗╚██╗ ██╔╝██║╚════██║
╚█████╔╝██║  ██║██║  ██║ ╚████╔╝ ██║███████║
 ╚════╝ ╚═╝  ╚═╝╚═╝  ╚═╝  ╚═══╝  ╚═╝╚══════╝  v2.0.0
```

---

## ✨ Key Features

| Feature | Description |
| :--- | :--- |
| 🎛️ **Interactive Model Downloader** | Built-in GUI and CLI model selector with **Select All**, progress meters, and custom model tag entry. |
| 🛡️ **100% Private & Local** | All AI inferences, memory, and logs stay strictly on your local hardware. Zero external tracking. |
| ⚡ **Reactive Sci-Fi Web Interface** | Modern React + Vite frontend featuring real-time audio wave analysis, Arc Reactor status indicators, and glassmorphism themes. |
| 🧠 **Multi-Model Intelligence** | Seamlessly switch between code completion (`qwen2.5-coder`), general reasoning (`llama3`), math (`deepseek-r1`), and technical chat (`gemma2`, `phi4`). |
| 📦 **One-Click Release Packager** | Automated release builder (`build_release.py`) that compiles production bundles and builds standalone `.zip` and `.tar.gz` releases. |
| 💻 **Universal OS Integration** | Native shortcuts, Start Menu integration, `.desktop` app menu entries, and global `jarvis` CLI commands. |

---

## 🏗️ System Architecture

```mermaid
graph TD
    %% Custom Styling
    classDef client fill:#0a0f1a,stroke:#00d4ff,stroke-width:2px,color:#c8d8e8;
    classDef engine fill:#0d1b2a,stroke:#00ff88,stroke-width:2px,color:#c8d8e8;
    classDef storage fill:#1b263b,stroke:#ffd700,stroke-width:2px,color:#c8d8e8;
    classDef installer fill:#0f172a,stroke:#ff4466,stroke-width:2px,color:#c8d8e8;

    subgraph ClientLayer ["🖥️ User Interfaces"]
        GUI["React 18 + Vite Web App (http://localhost:5173)"]:::client
        InstallerGUI["JarvisInstaller GUI (Tkinter + PyInstaller)"]:::client
        CLI["CLI Launcher (jarvis / start-jarvis.sh)"]:::client
    end

    subgraph CoreEngine ["⚡ Local AI & Execution Engine"]
        OllamaEngine["Ollama AI Daemon (Port 11434)"]:::engine
        PyBackend["Python Orchestrator (jarvis.py / jarvis_chat.py)"]:::engine
    end

    subgraph ModelStorage ["🧠 Quantized Model Repository"]
        M1["Qwen 2.5 Coder (1.5B / 14B)"]:::storage
        M2["DeepSeek R1 (14B Reasoning)"]:::storage
        M3["Meta Llama 3 (8B General)"]:::storage
        M4["Google Gemma 2 & Phi-4"]:::storage
    end

    subgraph ReleasePipeline ["📦 Packaging & Deployment"]
        Packager["build_release.py"]:::installer
        DistZip["Jarvis-Release-v2.0.0.zip"]:::installer
        DistTar["Jarvis-Release-v2.0.0.tar.gz"]:::installer
    end

    GUI <--> PyBackend
    PyBackend <--> OllamaEngine
    InstallerGUI -->|Pulls Selected Models| OllamaEngine
    OllamaEngine --> M1
    OllamaEngine --> M2
    OllamaEngine --> M3
    OllamaEngine --> M4
    Packager --> DistZip
    Packager --> DistTar
```

---

## 📊 Local AI Models Matrix

Choose from a curated collection of local models optimized for varying hardware specs and tasks:

```mermaid
gantt
    title AI Model Memory & VRAM Requirements
    dateFormat  X
    axisFormat %s GB

    section Lightweight
    Qwen 2.5 Coder 1.5B (1.0 GB)   :active, 0, 1
    section Balanced
    Meta Llama 3 8B (4.7 GB)      :crit, 0, 5
    Google Gemma 2 9B (5.4 GB)     :active, 0, 6
    section Heavy Reasoning
    DeepSeek R1 14B (9.0 GB)       :active, 0, 9
    Qwen 2.5 Coder 14B (9.0 GB)    :crit, 0, 9
    Microsoft Phi-4 14B (9.1 GB)   :active, 0, 9
```

| Model Tag | Domain / Specialty | Size | Recommended VRAM/RAM | Included in "Select All" |
| :--- | :--- | :---: | :---: | :---: |
| **`qwen2.5-coder:1.5b`** | Fast Code Auto-completion & Light Chat | `1.0 GB` | `2 GB+` | ✅ (Default) |
| **`llama3:8b`** | Meta General Intelligence & Conversational AI | `4.7 GB` | `6 GB+` | ✅ |
| **`deepseek-r1:14b`** | Deep Logical Reasoning, Math & Complex Problem Solving | `9.0 GB` | `10 GB+` | ✅ |
| **`qwen2.5-coder:14b`** | Full-Stack Software Engineering & Refactoring | `9.0 GB` | `10 GB+` | ✅ |
| **`gemma2:9b`** | Google High-Precision Multilingual Assistant | `5.4 GB` | `8 GB+` | ✅ |
| **`phi4`** | Microsoft Synthetic Reasoning & Data Analysis | `9.1 GB` | `10 GB+` | ✅ |

---

## 🚀 Quick Start & Installation

### Option 1: Graphical Setup Wizard (Recommended)

1. Run the interactive installer:
   ```bash
   python3 jarvis-installer/install_gui.py
   ```
2. Navigate to the **`🤖 Select AI Models`** tab.
3. Check individual models or click **`☑ Select All`**.
4. Click **`⚡ DOWNLOAD & INSTALL ⚡`** and watch real-time setup logs in the **`📜 System Log`** tab.

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant GUI as Jarvis Installer GUI
    participant Sys as System Environment
    participant Ol as Ollama AI Engine
    participant Web as React Web App

    User->>GUI: Launch install_gui.py
    GUI->>Sys: Detect OS, Python, Node.js & Ollama
    User->>GUI: Select AI Models (or "Select All")
    GUI->>Ol: Pull Selected Models (qwen, llama3, deepseek, etc.)
    Ol-->>GUI: Stream real-time download status
    GUI->>Web: npm install & npm run build
    GUI->>Sys: Generate Desktop Shortcuts & `jarvis` CLI
    GUI-->>User: 🚀 Launch J.A.R.V.I.S. at http://localhost:5173
```

---

### Option 2: Linux / macOS Terminal Setup

```bash
cd jarvis-installer
chmod +x install.sh
./install.sh
```
> *Follow the interactive prompt to enter choices `1-6`, `A` for All, or `S` to skip model downloads.*

---

### Option 3: Windows One-Click Installer

1. Right-click **`jarvis-installer/install-windows.bat`** and choose **Run as Administrator**.
2. Enter your model choice when prompted (`A` for All, `1-6` for individual models).
3. Double-click the newly generated **J.A.R.V.I.S.** Desktop icon!

---

## 📦 Release Packager

To build a fresh production release archive containing all frontend assets, scripts, installer executables, and documentation:

```bash
python3 build_release.py
```

This generates standalone release archives in `dist/release/`:
- **`dist/release/Jarvis-Release-v2.0.0.zip`** *(Windows / Universal)*
- **`dist/release/Jarvis-Release-v2.0.0.tar.gz`** *(Linux / macOS)*

---

## 🛠️ Technology Stack

<div align="center">

| Core Logic & Agents | Local AI Infrastructure | Web Frontend | Package Management |
| :---: | :---: | :---: | :---: |
| ![Python](https://img.shields.io/badge/Python_3.10+-3776AB?style=flat-square&logo=python&logoColor=white) | ![Ollama](https://img.shields.io/badge/Ollama-000000?style=flat-square&logo=ollama&logoColor=white) | ![React](https://img.shields.io/badge/React_18-61DAFB?style=flat-square&logo=react&logoColor=black) | ![npm](https://img.shields.io/badge/npm_10-CB3837?style=flat-square&logo=npm&logoColor=white) |
| ![Bash](https://img.shields.io/badge/Shell_Script-4EAA25?style=flat-square&logo=gnu-bash&logoColor=white) | ![CUDA](https://img.shields.io/badge/NVIDIA_CUDA-76B900?style=flat-square&logo=nvidia&logoColor=white) | ![Vite](https://img.shields.io/badge/Vite_5-646CFF?style=flat-square&logo=vite&logoColor=white) | ![PyInstaller](https://img.shields.io/badge/PyInstaller-FFD700?style=flat-square&logo=python&logoColor=black) |

</div>

---

## 📜 License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.

---

<div align="center">
  <sub>Built with ❤️ by <b>Muhammad Abuzar Qureshi</b> (<a href="https://github.com/aimuhammadabuzarqureshi-cloud">@aimuhammadabuzarqureshi-cloud</a>).</sub>
</div>

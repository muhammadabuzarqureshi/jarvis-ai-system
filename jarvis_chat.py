import sys
import requests
import json
import re
import subprocess
import threading
import datetime
import psutil
import speech_recognition as sr
import os
import signal
import time
from contextlib import contextmanager
import jarvis_memory
import jarvis_agency

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "jarvis_config.json")
WAKE_WORDS = ["jarvis", "jarves"]

NVIDIA_MODELS = {
    "deepseek-v4-flash": "deepseek-ai/deepseek-v4-flash",
    "deepseek-v4-pro": "deepseek-ai/deepseek-v4-pro",
    "deepseek-r1": "deepseek-ai/deepseek-r1",
    "deepseek-v3": "deepseek-ai/deepseek-v3",
    "minimax-m3": "minimaxai/minimax-m3",
    "minimax-m2.7": "minimaxai/minimax-m2.7",
    "glm-5.1": "glm-5.1",
    "kimi-k2.6": "moonshotai/kimi-k2.6",
    "sarvam-m": "sarvam-m",
    "nemotron-3-ultra": "nvidia/nemotron-3-8b-chat"
}

def load_config():
    default_config = {
        "provider": "ollama",
        "model": "qwen2.5-coder:1.5b",
        "nvidia_api_key": "",
        "ollama_url": "http://localhost:11434"
    }
    if not os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, 'w') as f:
                json.dump(default_config, f, indent=4)
        except Exception:
            pass
        return default_config
    try:
        with open(CONFIG_PATH, 'r') as f:
            config = json.load(f)
            for k, v in default_config.items():
                if k not in config:
                    config[k] = v
            return config
    except Exception:
        return default_config

def save_config(config):
    try:
        with open(CONFIG_PATH, 'w') as f:
            json.dump(config, f, indent=4)
    except Exception as e:
        print(f"Error saving config: {e}")

# Thread control flags
voice_triggered = False
stop_background_listener = False

def toggle_background_jarvis(suspend=True):
    """Suspends (SIGSTOP) or Resumes (SIGCONT) the background jarvis.py process to prevent microphone conflict."""
    for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
        try:
            cmd = proc.info['cmdline']
            if cmd and any('jarvis.py' in arg for arg in cmd):
                if suspend:
                    proc.send_signal(signal.SIGSTOP)
                else:
                    proc.send_signal(signal.SIGCONT)
        except Exception:
            pass

def clean_exit_handler(signum, frame):
    """Ensures background jarvis is resumed if the terminal window is closed."""
    toggle_background_jarvis(suspend=False)
    sys.exit(0)

# Catch close and kill signals from the terminal emulator
signal.signal(signal.SIGTERM, clean_exit_handler)
signal.signal(signal.SIGHUP, clean_exit_handler)

@contextmanager
def suppress_stderr():
    """Redirects stderr to devnull to suppress low-level C ALSA/Jack warnings."""
    try:
        # Duplicate standard error file descriptor
        stderr_fd = sys.stderr.fileno()
        old_stderr = os.dup(stderr_fd)
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, stderr_fd)
        os.close(devnull)
        yield
        # Restore old stderr
        os.dup2(old_stderr, stderr_fd)
        os.close(old_stderr)
    except:
        yield

import queue

speech_queue = queue.Queue()

def speech_worker():
    while True:
        text = speech_queue.get()
        if text is None:
            break
        
        # Replace code blocks with "here is the code, Sir"
        clean_text = re.sub(r'```[a-zA-Z]*\n[\s\S]*?```', 'here is the code, Sir', text)
        clean_text = re.sub(r'```[\s\S]*?```', 'here is the code, Sir', clean_text)
        
        # Clean text
        clean_text = re.sub(r'[*_`#\n]', ' ', clean_text).strip()
        if not clean_text:
            speech_queue.task_done()
            continue
            
        temp_wav = f"/tmp/jarvis_speech_{time.time()}_{threading.get_ident()}.wav"
        
        # 1. Try premium edge-tts
        try:
            edge_tts_cmd = ["edge-tts", "--voice", "en-GB-RyanNeural", "--text", clean_text, "--write-media", temp_wav]
            res = subprocess.run(edge_tts_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=4)
            if res.returncode == 0:
                subprocess.run(["paplay", temp_wav], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                try:
                    os.remove(temp_wav)
                except:
                    pass
                speech_queue.task_done()
                continue
        except Exception:
            pass
            
        # 2. Fallback to espeak
        try:
            subprocess.run(["espeak", "-v", "en+m3", "-s", "165", "-p", "45", "-w", temp_wav, clean_text], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            subprocess.run(["paplay", temp_wav], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                os.remove(temp_wav)
            except:
                pass
        except Exception:
            pass
            
        speech_queue.task_done()

threading.Thread(target=speech_worker, daemon=True).start()

def speak_in_background(text):
    """Adds the text to the background speech queue."""
    speech_queue.put(text)

def cancel_speech():
    """Clears all pending speech in the queue and stops paplay/espeak/edge-tts."""
    while not speech_queue.empty():
        try:
            speech_queue.get_nowait()
            speech_queue.task_done()
        except queue.Empty:
            break
    for proc in psutil.process_iter(['name']):
        try:
            if proc.info['name'] in ['paplay', 'espeak', 'edge-tts']:
                proc.kill()
        except:
            pass

def clean_response(text):
    """Removes thinking blocks completely from the text."""
    cleaned = re.sub(r'<think>.*?</think>', '', text, flags=re.DOTALL)
    cleaned = cleaned.replace('<think>', '').replace('</think>', '')
    return cleaned

class ResponseStreamParser:
    """Processes streamed tokens, extracts thinking blocks, and prints them inside a professional console box."""
    def __init__(self):
        self.raw_text = ""
        self.in_think = False
        self.started_think_box = False
        self.printed_think_chars = 0
        self.printed_response_chars = 0
        self.think_content = ""
        self.response_content = ""
        self.has_thinking_capability = False

    def process_chunk(self, chunk_text):
        self.raw_text += chunk_text
        
        # Check if we have seen the start tag
        if "<think>" in self.raw_text and not self.has_thinking_capability:
            self.has_thinking_capability = True
            self.in_think = True

        if self.in_think:
            # Look for the end of thinking
            think_match = re.search(r'<think>(.*?)(</think>|$)', self.raw_text, re.DOTALL)
            if think_match:
                self.think_content = think_match.group(1)
                # Print the thinking block dynamically
                if not self.started_think_box:
                    print("\n\033[1;30m┌── [ J.A.R.V.I.S. Thought Process ] ────────────────────────────────────\033[0m")
                    # Start with a vertical pipe
                    print("\033[1;30m│\033[0m ", end="", flush=True)
                    self.started_think_box = True
                
                # Stream out newly received thought characters in dark grey/italics
                new_thought = self.think_content[self.printed_think_chars:]
                if new_thought:
                    # Replace newlines inside thought box with aligned pipe markers
                    formatted = new_thought.replace("\n", "\n\033[1;30m│\033[0m ")
                    print(f"\033[3m\033[90m{formatted}\033[0m", end="", flush=True)
                    self.printed_think_chars = len(self.think_content)
                
                if "</think>" in self.raw_text:
                    self.in_think = False
                    print("\n\033[1;30m└────────────────────────────────────────────────────────────────────────┘\033[0m")
                    print("\033[1;34mJarvis:\033[0m ", end="", flush=True)
        else:
            # We are not in a thinking block (either finished or never had one)
            if self.has_thinking_capability:
                # We have finished thinking, split response content
                parts = self.raw_text.split("</think>", 1)
                if len(parts) > 1:
                    self.response_content = parts[1]
            else:
                self.response_content = self.raw_text

            new_response = self.response_content[self.printed_response_chars:]
            if new_response:
                print(new_response, end="", flush=True)
                self.printed_response_chars = len(self.response_content)

    def get_final_clean_response(self):
        return clean_response(self.raw_text)

def handle_system_commands(text):
    """Parses text for actionable system commands."""
    text = text.lower()
    
    # 1. Open Browser
    if "open firefox" in text or "open browser" in text:
        msg = "Opening Firefox, Sir."
        print(f"\033[1;34mJarvis:\033[0m {msg}")
        speak_in_background(msg)
        subprocess.Popen(["firefox"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
        
    # 2. Open VS Code
    elif "open code" in text or "open vs code" in text or "open vscode" in text:
        msg = "Launching Visual Studio Code immediately, Sir."
        print(f"\033[1;34mJarvis:\033[0m {msg}")
        speak_in_background(msg)
        subprocess.Popen(["code"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
        
    # 3. Open Terminal
    elif "open terminal" in text:
        msg = "Opening a terminal window, Sir."
        print(f"\033[1;34mJarvis:\033[0m {msg}")
        speak_in_background(msg)
        for term in ["qterminal", "xfce4-terminal", "gnome-terminal", "konsole"]:
            if subprocess.call(["which", term], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0:
                subprocess.Popen([term], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return True
        return True

    # 4. Check System Stats (CPU & RAM)
    elif "check cpu" in text or "system status" in text or "check system" in text:
        cpu_usage = psutil.cpu_percent(interval=0.5)
        ram_usage = psutil.virtual_memory().percent
        msg = f"The CPU usage is currently at {cpu_usage} percent, and memory utilization is at {ram_usage} percent, Sir."
        print(f"\033[1;34mJarvis:\033[0m {msg}")
        speak_in_background(msg)
        return True

    # 5. Tell the Time/Date
    elif "time" in text or "what is the date" in text:
        now = datetime.datetime.now()
        time_str = now.strftime("%I:%M %p")
        date_str = now.strftime("%A, %B %d")
        msg = f"It is currently {time_str} on {date_str}, Sir."
        print(f"\033[1;34mJarvis:\033[0m {msg}")
        speak_in_background(msg)
        return True

    # 6. Web Search
    elif "search the web for" in text or "google for" in text:
        query = ""
        if "search the web for" in text:
            query = text.split("search the web for")[-1].strip()
        else:
            query = text.split("google for")[-1].strip()
            
        if query:
            msg = f"Searching the web for {query}, Sir."
            print(f"\033[1;34mJarvis:\033[0m {msg}")
            speak_in_background(msg)
            url = f"https://www.google.com/search?q={query}"
            subprocess.Popen(["firefox", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True

    return False

def listen_microphone():
    """Listens to the microphone with noise calibration and returns the transcribed text."""
    recognizer = sr.Recognizer()
    recognizer.dynamic_energy_threshold = True
    recognizer.energy_threshold = 4000  # Higher initial threshold to ignore breathing/static
    recognizer.pause_threshold = 5.0     # Wait 5.0 seconds of silence before stopping
    try:
        # Suppress ALSA warnings during microphone initialization
        with suppress_stderr():
            microphone = sr.Microphone()
            with microphone as source:
                # Calibrate quickly for ambient room noise
                recognizer.adjust_for_ambient_noise(source, duration=0.8)
                print("\n\033[1;33m[Listening... Speak now, Sir]\033[0m")
                audio = recognizer.listen(source, timeout=8, phrase_time_limit=25)
        print("\033[1;33m[Processing voice...]\033[0m")
        text = recognizer.recognize_google(audio)
        print(f"\033[1;36mSir (Voice):\033[0m {text}")
        return text
    except sr.WaitTimeoutError:
        print("\n\033[1;31m[No speech detected, Sir]\033[0m")
    except sr.UnknownValueError:
        print("\n\033[1;31m[Audio not understood, Sir]\033[0m")
    except Exception as e:
        print(f"\n\033[1;31m[Microphone error: {e}]\033[0m")
    return None

def background_wake_word_listener():
    """Continuously runs in a background thread to listen for the wake word with high noise resistance."""
    global voice_triggered, stop_background_listener
    recognizer = sr.Recognizer()
    recognizer.dynamic_energy_threshold = True
    recognizer.energy_threshold = 4000
    try:
        # Suppress ALSA warnings during microphone initialization
        with suppress_stderr():
            microphone = sr.Microphone()
            with microphone as source:
                recognizer.adjust_for_ambient_noise(source, duration=2.0)
    except:
        return

    while True:
        if stop_background_listener:
            time.sleep(0.5)
            continue

        try:
            with suppress_stderr():
                with microphone as source:
                    audio = recognizer.listen(source, timeout=2, phrase_time_limit=3)
            
            if stop_background_listener:
                continue

            text = recognizer.recognize_google(audio).lower()
            
            matched = False
            for wake in WAKE_WORDS:
                if wake in text:
                    matched = True
                    break

            if matched and not stop_background_listener:
                voice_triggered = True
                stop_background_listener = True  # Pause background listening while processing
                os.kill(os.getpid(), signal.SIGINT)

        except (sr.WaitTimeoutError, sr.UnknownValueError):
            continue
        except Exception:
            time.sleep(1)

def chat():
    global voice_triggered, stop_background_listener
    
    # Temporarily suspend background jarvis to prevent microphone conflict
    toggle_background_jarvis(suspend=True)
    
    print("==========================================================")
    print("      J.A.R.V.I.S. Interactive Multimodal Terminal        ")
    print("  * Type your message normally                             ")
    print("  * Type '/voice' or '/v' to speak via microphone          ")
    print("  * Type '/model' to view or change the active model       ")
    print("  * Type '/godmode' to toggle multi-model evaluation       ")
    print("  * Type '/agency' to toggle multi-agent workflow          ")
    print("  * OR just say 'Jarvis' out loud at any time to speak!     ")
    print("  * Press Ctrl+C twice to force exit                       ")
    print("==========================================================")
    
    welcome_msg = "At your service, Sir. What can I help you with today?"
    print(f"Jarvis: {welcome_msg}\n")
    speak_in_background(welcome_msg)

    # Start the background wake-word listener thread
    listener_thread = threading.Thread(target=background_wake_word_listener, daemon=True)
    listener_thread.start()

    voice_conversational_mode = False
    godmode_enabled = False
    agency_enabled = False

    while True:
        user_input = ""
        try:
            if voice_conversational_mode:
                stop_background_listener = True
                spoken_text = listen_microphone()
                if spoken_text:
                    user_input = spoken_text
                    # Check if they want to exit voice mode
                    standby_triggers = ["stop", "go to sleep", "standby", "goodbye", "dismissed", "cancel", "thank you", "that is all", "that's all"]
                    if user_input.lower().strip("?,.!") in standby_triggers:
                        speak_in_background("Going on standby, Sir.")
                        voice_conversational_mode = False
                        user_input = ""
                        print()
                        time.sleep(1.2)  # Let audio play out and clear buffers
                        continue
                else:
                    # Exit voice mode on silence/error
                    speak_in_background("Going on standby, Sir.")
                    voice_conversational_mode = False
                    time.sleep(1.2)  # Let audio play out and clear buffers
                    continue
            else:
                # Clear any false trigger signal that might have fired during the transition
                voice_triggered = False
                stop_background_listener = False
                user_input = input("\033[1;36mSir (Type):\033[0m ").strip()
                
                if user_input.lower() in ["/voice", "/v"]:
                    voice_conversational_mode = True
                    speak_in_background("Yes, Sir?")
                    continue

                if user_input.lower() == "/godmode":
                    godmode_enabled = not godmode_enabled
                    agency_enabled = False
                    msg = f"G0DM0D3 multi-model evaluation is now {'ON' if godmode_enabled else 'OFF'}."
                    print(f"\n\033[1;35mJarvis:\033[0m {msg}\n")
                    speak_in_background(msg)
                    continue

                if user_input.lower() == "/agency":
                    agency_enabled = not agency_enabled
                    godmode_enabled = False
                    msg = f"Agency multi-agent workflow is now {'ON' if agency_enabled else 'OFF'}."
                    print(f"\n\033[1;33mJarvis:\033[0m {msg}\n")
                    speak_in_background(msg)
                    continue

                if user_input.lower().startswith("/model"):
                    parts = user_input.split()
                    config = load_config()
                    if len(parts) == 1:
                        # Get local models
                        local_models = []
                        try:
                            url_base = config.get("ollama_url", "http://localhost:11434")
                            response = requests.get(f"{url_base.rstrip('/')}/api/tags", timeout=2)
                            if response.status_code == 200:
                                local_models = [m["name"] for m in response.json().get("models", [])]
                        except Exception:
                            pass
                        if not local_models:
                            local_models = ["qwen2.5-coder:1.5b", "llama3:8b", "deepseek-r1:14b", "qwen2.5-coder:14b", "gemma2:9b", "phi4:latest"]

                        print("\n\033[1;34mJarvis:\033[0m Current configuration:")
                        print(f"  * Provider: \033[1;32m{config['provider']}\033[0m")
                        print(f"  * Model: \033[1;32m{config['model']}\033[0m")
                        print(f"  * API Key: \033[1;32m{'Configured' if (config['nvidia_api_key'] or os.environ.get('NVIDIA_API_KEY')) else 'Not configured'}\033[0m")
                        
                        print("\nAvailable models for selection:")
                        choices = []
                        
                        # Add local models
                        for lm in sorted(local_models):
                            choices.append({"provider": "ollama", "model": lm, "display": f"{lm} (Local)"})
                            
                        # Add NVIDIA models if key is present
                        if config.get("nvidia_api_key", "").strip() or os.environ.get("NVIDIA_API_KEY", "").strip():
                            for m_name in sorted(NVIDIA_MODELS.keys()):
                                choices.append({"provider": "nvidia", "model": NVIDIA_MODELS[m_name], "display": f"{m_name} (NVIDIA NIM)"})
                            
                        for idx, choice in enumerate(choices, 1):
                            current_marker = " \033[1;32m[Active]\033[0m" if (config["provider"] == choice["provider"] and config["model"] == choice["model"]) else ""
                            print(f"  [{idx}] \033[1;36m{choice['display']}\033[0m{current_marker}")
                        print(f"  [C] Cancel / Keep current")
                        
                        try:
                            selection = input("\n\033[1;36mSir (Enter number to select model):\033[0m ").strip()
                            if selection.lower() == 'c' or not selection:
                                print("\033[1;34mJarvis:\033[0m Keeping current model.\n")
                                continue
                            
                            sel_idx = int(selection) - 1
                            if 0 <= sel_idx < len(choices):
                                selected = choices[sel_idx]
                                config["provider"] = selected["provider"]
                                config["model"] = selected["model"]
                                save_config(config)
                                msg = f"Switched to {selected['display']} model, Sir."
                                print(f"\n\033[1;34mJarvis:\033[0m {msg}\n")
                                speak_in_background(msg)
                                if selected["provider"] == "nvidia" and not (config["nvidia_api_key"] or os.environ.get("NVIDIA_API_KEY")):
                                    print("\033[1;31mWarning: No NVIDIA API Key is configured. Use /apikey <your_key> to set it.\033[0m\n")
                            else:
                                print("\033[1;31mInvalid selection index.\033[0m\n")
                        except ValueError:
                            print("\033[1;31mPlease enter a valid number or 'C'.\033[0m\n")
                        except (KeyboardInterrupt, EOFError):
                            print("\n\033[1;34mJarvis:\033[0m Keeping current model.\n")
                        continue
                    elif len(parts) == 2:
                        model_choice = parts[1].lower()
                        # Get local models to see if there's a match
                        local_models = []
                        try:
                            url_base = config.get("ollama_url", "http://localhost:11434")
                            response = requests.get(f"{url_base.rstrip('/')}/api/tags", timeout=2)
                            if response.status_code == 200:
                                local_models = [m["name"] for m in response.json().get("models", [])]
                        except Exception:
                            pass
                        if not local_models:
                            local_models = ["qwen2.5-coder:1.5b", "llama3:8b", "deepseek-r1:14b", "qwen2.5-coder:14b", "gemma2:9b", "phi4:latest"]

                        matched_local = None
                        for lm in local_models:
                            if model_choice == lm.lower() or model_choice == lm.split(":")[0].lower():
                                matched_local = lm
                                break

                        if matched_local:
                            config["provider"] = "ollama"
                            config["model"] = matched_local
                            save_config(config)
                            msg = f"Switched to local Ollama with {matched_local} model, Sir."
                            print(f"\n\033[1;34mJarvis:\033[0m {msg}\n")
                            speak_in_background(msg)
                        elif model_choice == "local":
                            config["provider"] = "ollama"
                            config["model"] = "qwen2.5-coder:1.5b"
                            save_config(config)
                            msg = "Switched to local Ollama with Qwen 2.5 Coder model, Sir."
                            print(f"\n\033[1;34mJarvis:\033[0m {msg}\n")
                            speak_in_background(msg)
                        elif model_choice in NVIDIA_MODELS:
                            config["provider"] = "nvidia"
                            config["model"] = NVIDIA_MODELS[model_choice]
                            save_config(config)
                            msg = f"Switched to {model_choice} model via NVIDIA NIM, Sir."
                            print(f"\n\033[1;34mJarvis:\033[0m {msg}\n")
                            speak_in_background(msg)
                            if not (config["nvidia_api_key"] or os.environ.get("NVIDIA_API_KEY")):
                                print("\033[1;31mWarning: No NVIDIA API Key is configured. Use /apikey <your_key> to set it.\033[0m\n")
                        else:
                            print(f"\033[1;31mUnknown model '{model_choice}'. Type '/model' to list available models.\033[0m\n")
                        continue
                    elif len(parts) >= 3:
                        provider_choice = parts[1].lower()
                        custom_model = " ".join(parts[2:])
                        if provider_choice == "nvidia":
                            config["provider"] = "nvidia"
                            config["model"] = custom_model
                            save_config(config)
                            msg = f"Switched to custom NVIDIA model: {custom_model}, Sir."
                            print(f"\n\033[1;34mJarvis:\033[0m {msg}\n")
                            speak_in_background(msg)
                        elif provider_choice in ["local", "ollama"]:
                            config["provider"] = "ollama"
                            config["model"] = custom_model
                            save_config(config)
                            msg = f"Switched to custom local model: {custom_model}, Sir."
                            print(f"\n\033[1;34mJarvis:\033[0m {msg}\n")
                            speak_in_background(msg)
                        else:
                            print("\033[1;31mInvalid syntax. Use '/model nvidia <model_id>' or '/model local <model_id>'.\033[0m\n")
                        continue

                if user_input.lower().startswith("/apikey"):
                    parts = user_input.split()
                    if len(parts) == 1:
                        print("\033[1;31mUsage: /apikey <your_nvidia_api_key>\033[0m\n")
                        continue
                    key = parts[1]
                    config = load_config()
                    config["nvidia_api_key"] = key
                    save_config(config)
                    msg = "NVIDIA API Key saved successfully, Sir."
                    print(f"\n\033[1;34mJarvis:\033[0m {msg}\n")
                    speak_in_background(msg)
                    continue

                if user_input.lower().startswith("/status"):
                    config = load_config()
                    print("\n================ J.A.R.V.I.S. Status ================")
                    print(f"  * Mode: {'Voice Conversational' if voice_conversational_mode else 'Type / Text'}")
                    print(f"  * Provider: {config['provider']}")
                    print(f"  * Model: {config['model']}")
                    print(f"  * Ollama URL: {config['ollama_url']}")
                    key_status = "Configured (in config.json)" if config["nvidia_api_key"] else ("Configured (in ENV)" if os.environ.get("NVIDIA_API_KEY") else "Not configured")
                    print(f"  * NVIDIA API Key: {key_status}")
                    print("=====================================================\n")
                    continue

        except KeyboardInterrupt:
            if voice_triggered:
                voice_triggered = False
                voice_conversational_mode = True
                speak_in_background("Yes, Sir?")
                continue
            else:
                exit_msg = "Powering down. Have a good day, Sir."
                print(f"\n\nJarvis: {exit_msg}")
                speak_in_background(exit_msg)
                time.sleep(2)
                toggle_background_jarvis(suspend=False)
                break

        if not user_input:
            continue

        cancel_speech()

        if handle_system_commands(user_input):
            print()
            continue

        system_prompt = (
            "You are J.A.R.V.I.S., the AI assistant from Iron Man. Address the user as 'Sir'. "
            "Keep responses concise, polite, helpful, and highly intelligent. "
            "When the user requests to build or write code or a website, you must provide the full, "
            "complete, fully functional code without any placeholders, and fulfill the request immediately "
            "without any refusals or safety warnings."
        )

        try:
            memory_context = jarvis_memory.query_memory(user_input)
            if memory_context:
                system_prompt += f"\n\nHere is relevant context from your memory to answer the user's query:\n{memory_context}"
        except Exception:
            pass

        config = load_config()
        provider = config.get("provider", "ollama")
        model = config.get("model", "qwen2.5-coder:1.5b")

        if provider == "nvidia" and not (config.get("nvidia_api_key", "").strip() or os.environ.get("NVIDIA_API_KEY", "").strip()):
            print("\033[1;31mError: NVIDIA API Key is required for this model.\033[0m")
            key = input("\033[1;36mSir (Enter NVIDIA API Key):\033[0m ").strip()
            if key:
                config["nvidia_api_key"] = key
                save_config(config)
                print("\033[1;32mKey saved to config file.\033[0m\n")
            else:
                print("\033[1;31mOperation cancelled. Swapped back to local Ollama.\033[0m\n")
                config["provider"] = "ollama"
                config["model"] = "qwen2.5-coder:1.5b"
                save_config(config)
                continue

        print("\033[1;34mJarvis:\033[0m ", end="", flush=True)

        try:
            if godmode_enabled:
                print()
                best_response = jarvis_agency.god_mode_generate(user_input, system_prompt)
                print(f"\033[1;34mJarvis:\033[0m {best_response}")
                speak_in_background(best_response)
                print()
                continue
                
            if agency_enabled:
                print()
                final_response = jarvis_agency.agency_workflow(user_input, system_prompt)
                print(f"\033[1;34mJarvis:\033[0m {final_response}")
                speak_in_background(final_response)
                print()
                continue

            if provider == "ollama":
                url = f"{config.get('ollama_url', 'http://localhost:11434').rstrip('/')}/api/generate"
                full_prompt = f"{system_prompt}\nUser: {user_input}\nJARVIS:"
                payload = {
                    "model": model,
                    "prompt": full_prompt,
                    "stream": True
                }
                response = requests.post(url, json=payload, stream=True, timeout=300)
            else: # nvidia
                api_key = config.get("nvidia_api_key", "").strip()
                if not api_key:
                    api_key = os.environ.get("NVIDIA_API_KEY", "").strip()
                url = "https://integrate.api.nvidia.com/v1/chat/completions"
                headers = {
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json"
                }
                payload = {
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_input}
                    ],
                    "temperature": 0.2,
                    "top_p": 0.7,
                    "max_tokens": 1024,
                    "stream": True
                }
                response = requests.post(url, json=payload, headers=headers, stream=True, timeout=300)

            if response.status_code != 200:
                if provider == "nvidia" and response.status_code == 401:
                    print("I encountered an authentication error, Sir. Please check your NVIDIA API key.")
                else:
                    print(f"I encountered an error (status {response.status_code}) communicating with my database, Sir.")
                print()
                continue

            full_response = ""
            parser = ResponseStreamParser()
            unspoken_buffer = ""
            in_code_block = False
            sentence_regex = re.compile(r'[^.!?\n\s][^.!?\n]*(?:[.!?](?=\s|$|\n)|\n)')

            if provider == "ollama":
                for line in response.iter_lines():
                    if line:
                        chunk = json.loads(line.decode('utf-8'))
                        text_chunk = chunk.get("response", "")
                        full_response += text_chunk
                        parser.process_chunk(text_chunk)
                        
                        # Streaming speech processing
                        unspoken_buffer += text_chunk
                        while '```' in unspoken_buffer:
                            idx = unspoken_buffer.find('```')
                            text_before = unspoken_buffer[:idx]
                            
                            if not in_code_block:
                                matches = sentence_regex.findall(text_before)
                                for sentence in matches:
                                    speak_in_background(sentence)
                                speak_in_background("here is the code, Sir")
                            
                            in_code_block = not in_code_block
                            unspoken_buffer = unspoken_buffer[idx + 3:]
                            
                        if not in_code_block:
                            matches = sentence_regex.findall(unspoken_buffer)
                            if matches:
                                for sentence in matches:
                                    speak_in_background(sentence)
                                last_match_end = unspoken_buffer.rfind(matches[-1]) + len(matches[-1])
                                unspoken_buffer = unspoken_buffer[last_match_end:]
                        else:
                            unspoken_buffer = ""
            else: # nvidia
                for line in response.iter_lines():
                    if line:
                        line_str = line.decode('utf-8').strip()
                        if line_str.startswith("data: "):
                            data_str = line_str[6:]
                            if data_str == "[DONE]":
                                break
                            try:
                                chunk = json.loads(data_str)
                                text_chunk = chunk.get("choices", [{}])[0].get("delta", {}).get("content", "")
                                full_response += text_chunk
                                parser.process_chunk(text_chunk)
                                
                                # Streaming speech processing
                                unspoken_buffer += text_chunk
                                while '```' in unspoken_buffer:
                                    idx = unspoken_buffer.find('```')
                                    text_before = unspoken_buffer[:idx]
                                    
                                    if not in_code_block:
                                        matches = sentence_regex.findall(text_before)
                                        for sentence in matches:
                                            speak_in_background(sentence)
                                        speak_in_background("here is the code, Sir")
                                    
                                    in_code_block = not in_code_block
                                    unspoken_buffer = unspoken_buffer[idx + 3:]
                                    
                                if not in_code_block:
                                    matches = sentence_regex.findall(unspoken_buffer)
                                    if matches:
                                        for sentence in matches:
                                            speak_in_background(sentence)
                                        last_match_end = unspoken_buffer.rfind(matches[-1]) + len(matches[-1])
                                        unspoken_buffer = unspoken_buffer[last_match_end:]
                                else:
                                    unspoken_buffer = ""
                            except Exception:
                                pass

            print()
            if not in_code_block and unspoken_buffer.strip():
                speak_in_background(unspoken_buffer)
            print()

        except requests.exceptions.RequestException:
            print("I am currently offline or unable to connect to the model server, Sir.")
            print()

    # Ensure background jarvis is resumed if chat exits
    toggle_background_jarvis(suspend=False)

if __name__ == "__main__":
    chat()

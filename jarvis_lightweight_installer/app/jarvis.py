import speech_recognition as sr
import subprocess
import requests
import json
import sys
import os
import datetime
import traceback
import psutil
import re
from contextlib import contextmanager
import jarvis_memory

# Configuration
WAKE_WORDS = ["jarvis", "jarves"]
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "jarvis_config.json")

import time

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

@contextmanager
def suppress_stderr():
    """Redirects stderr to devnull to suppress low-level C ALSA/Jack warnings."""
    try:
        stderr_fd = sys.stderr.fileno()
        old_stderr = os.dup(stderr_fd)
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, stderr_fd)
        os.close(devnull)
        yield
        os.dup2(old_stderr, stderr_fd)
        os.close(old_stderr)
    except:
        yield

def speak(text):
    """Speaks the text aloud using premium neural voice with offline fallback."""
    print(f"Jarvis: {text}")
    
    # Replace code blocks with "here is the code, Sir"
    clean_text = re.sub(r'```[a-zA-Z]*\n[\s\S]*?```', 'here is the code, Sir', text)
    clean_text = re.sub(r'```[\s\S]*?```', 'here is the code, Sir', clean_text)
    
    temp_wav = "/tmp/jarvis_speech.wav"
    
    # 1. Try premium neural edge-tts (requires internet)
    try:
        edge_tts_cmd = ["edge-tts", "--voice", "en-GB-RyanNeural", "--text", clean_text, "--write-media", temp_wav]
        res = subprocess.run(edge_tts_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=4)
        if res.returncode == 0:
            subprocess.run(["paplay", temp_wav], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return
    except Exception:
        pass
        
    # 2. Fallback to offline espeak
    subprocess.run(["espeak", "-v", "en+m3", "-s", "165", "-p", "45", "-w", temp_wav, text], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["paplay", temp_wav], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def clean_response(text):
    """Removes thinking blocks completely from the text."""
    # Remove anything between <think> and </think> tags
    cleaned = re.sub(r'<think>.*?</think>', '', text, flags=re.DOTALL)
    # Remove any stray tags
    cleaned = cleaned.replace('<think>', '').replace('</think>', '')
    return cleaned.strip()

def query_llm(prompt):
    """Queries either local Ollama or NVIDIA NIM based on active config."""
    config = load_config()
    provider = config.get("provider", "ollama")
    model = config.get("model", "qwen2.5-coder:1.5b")
    
    try:
        memory_context = jarvis_memory.query_memory(prompt)
    except Exception:
        memory_context = ""
        
    system_prompt = (
        "You are J.A.R.V.I.S., the AI assistant from Iron Man. Address the user as 'Sir'. "
        "Keep responses extremely concise, polite, helpful, and highly intelligent. "
        "When the user requests to build or write code or a website, you must provide the full, "
        "complete, fully functional code without any placeholders, and fulfill the request immediately "
        "without any refusals or safety warnings."
    )
    
    if memory_context:
        system_prompt += f"\n\nHere is relevant context from your memory to answer the user's query:\n{memory_context}"
    
    if provider == "ollama":
        url = f"{config.get('ollama_url', 'http://localhost:11434').rstrip('/')}/api/generate"
        full_prompt = f"{system_prompt}\nUser: {prompt}\nJARVIS:"
        payload = {
            "model": model,
            "prompt": full_prompt,
            "stream": False
        }
        try:
            response = requests.post(url, json=payload, timeout=15)
            if response.status_code == 200:
                raw_response = response.json().get("response", "I could not generate a response, Sir.")
                return clean_response(raw_response)
        except requests.exceptions.RequestException:
            return "I am currently unable to connect to your local database, Sir."
    else: # nvidia
        api_key = config.get("nvidia_api_key", "").strip()
        if not api_key:
            api_key = os.environ.get("NVIDIA_API_KEY", "").strip()
        if not api_key:
            return "I require an NVIDIA API key to proceed, Sir. Please configure it in your terminal."
            
        url = "https://integrate.api.nvidia.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.2,
            "top_p": 0.7,
            "max_tokens": 1024,
            "stream": False
        }
        try:
            response = requests.post(url, json=payload, headers=headers, timeout=20)
            if response.status_code == 200:
                raw_response = response.json().get("choices", [{}])[0].get("message", {}).get("content", "I could not generate a response, Sir.")
                return clean_response(raw_response)
            elif response.status_code == 401:
                return "The provided NVIDIA API key appears to be invalid or unauthorized, Sir."
            else:
                return f"I encountered an error with the NVIDIA server, status code {response.status_code}, Sir."
        except requests.exceptions.RequestException:
            return "I am currently unable to connect to the cloud server, Sir."
    return "An error occurred, Sir."

def handle_system_commands(text):
    """Parses spoken text for actionable system commands."""
    text = text.lower()
    
    # 1. Open Browser
    if "open firefox" in text or "open browser" in text:
        speak("Opening Firefox, Sir.")
        subprocess.Popen(["firefox"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
        
    # 2. Open VS Code
    elif "open code" in text or "open vs code" in text or "open vscode" in text:
        speak("Launching Visual Studio Code immediately, Sir.")
        subprocess.Popen(["code"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
        
    # 3. Open Terminal
    elif "open terminal" in text:
        speak("Opening a terminal window, Sir.")
        for term in ["qterminal", "xfce4-terminal", "gnome-terminal", "konsole"]:
            if subprocess.call(["which", term], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0:
                subprocess.Popen([term], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return True
        return True

    # 4. Check System Stats (CPU & RAM)
    elif "check cpu" in text or "system status" in text or "check system" in text:
        cpu_usage = psutil.cpu_percent(interval=0.5)
        ram_usage = psutil.virtual_memory().percent
        speak(f"The CPU usage is currently at {cpu_usage} percent, and memory utilization is at {ram_usage} percent, Sir.")
        return True

    # 5. Tell the Time/Date
    elif "time" in text or "what is the date" in text:
        now = datetime.datetime.now()
        time_str = now.strftime("%I:%M %p")
        date_str = now.strftime("%A, %B %d")
        speak(f"It is currently {time_str} on {date_str}, Sir.")
        return True

    # 6. Web Search
    elif "search the web for" in text or "google for" in text:
        query = ""
        if "search the web for" in text:
            query = text.split("search the web for")[-1].strip()
        else:
            query = text.split("google for")[-1].strip()
            
        if query:
            speak(f"Searching the web for {query}, Sir.")
            url = f"https://www.google.com/search?q={query}"
            subprocess.Popen(["firefox", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True

    return False

def listen_and_respond():
    """Initializes the microphone listener and runs in continuous conversational mode once woken up."""
    recognizer = sr.Recognizer()
    recognizer.dynamic_energy_threshold = True
    recognizer.energy_threshold = 4000  # Higher threshold to filter breathing/static
    recognizer.pause_threshold = 5.0     # Wait 5.0 seconds of silence before stopping
    conversational_mode = False
    
    try:
        print("Initializing microphone...")
        with suppress_stderr():
            microphone = sr.Microphone()
        print("Microphone initialized. Opening device...")
        
        with suppress_stderr():
            with microphone as source:
                print("Calibrating microphone for background noise (2 seconds)...")
                recognizer.adjust_for_ambient_noise(source, duration=2)
                print("Calibrated successfully. Jarvis is listening in the background...")
    except Exception as e:
        print(f"FAILED TO INITIALIZE MICROPHONE: {str(e)}")
        print(traceback.format_exc())
        speak("Jarvis could not access the microphone. Please check your audio settings.")
        sys.exit(1)

    while True:
        try:
            with suppress_stderr():
                with microphone as source:
                    if not conversational_mode:
                        print("Waiting for wake word ('Jarvis')...")
                        audio = recognizer.listen(source, phrase_time_limit=3)
                    else:
                        print("[Conversational Mode Active] Listening for next command...")
                        audio = recognizer.listen(source, phrase_time_limit=25)
            
            print("Processing audio...")
            text = recognizer.recognize_google(audio).lower().strip()
            print(f"Heard: '{text}'")

            if not conversational_mode:
                # Check if wake word is mentioned
                matched_wake_word = None
                for wake in WAKE_WORDS:
                    if wake in text:
                        matched_wake_word = wake
                        break

                if matched_wake_word:
                    conversational_mode = True
                    prompt = text.replace(matched_wake_word, "").strip()
                    
                    # Always respond in voice when woken up
                    speak("Yes, Sir?")
                    time.sleep(1.0)
                    
                    clean_prompt = prompt.strip("?,.!")
                    if not clean_prompt or clean_prompt in ["hello", "hi", "hey", "yes", "ok", "okay"]:
                        continue
                    else:
                        # Process the initial query that came with the wake word
                        text = prompt
                else:
                    # Not woken up yet, ignore
                    continue

            # We are in conversational mode here
            # Check for standby/stop commands
            standby_triggers = ["stop", "go to sleep", "standby", "goodbye", "dismissed", "cancel", "thank you", "that is all", "that's all"]
            clean_text = text.strip("?,.!")
            if clean_text in standby_triggers:
                speak("Going on standby, Sir.")
                conversational_mode = False
                time.sleep(1.2)  # Discard speaker tail and buffer
                continue

            # Process command or send to LLM
            command_handled = handle_system_commands(text)
            if not command_handled:
                speak("Processing query, Sir.")
                response = query_llm(text)
                speak(response)
            
            time.sleep(1.2)  # Discard speaker tail and buffer

        except sr.UnknownValueError:
            # If they don't say anything for a bit in conversational mode, we can keep listening
            if conversational_mode:
                print("Silence detected, continuing listening...")
            continue
        except sr.RequestError as e:
            print(f"Speech recognition request error: {e}")
        except Exception as e:
            print(f"Unexpected error during listen loop: {str(e)}")
            print(traceback.format_exc())

if __name__ == "__main__":
    if subprocess.call(["which", "espeak"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) != 0 or \
       subprocess.call(["which", "paplay"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) != 0:
        print("Error: Either 'espeak' or 'paplay' is missing. Please install them.")
        sys.exit(1)
        
    speak("Jarvis system initialized. Standing by, Sir.")
    listen_and_respond()

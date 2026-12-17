"""J.A.R.V.I.S. in the terminal: type or speak.

    python jarvis_chat.py [--mute]
"""

import getpass
import os
import queue
import re
import sys
import threading

import jarvis_agency
import jarvis_memory
from jarvis_core import (
    AIError, DEFAULT_MODEL, SYSTEM_PROMPT, clean_response, is_cloud_model, load_config, local_models,
    nvidia_key, nvidia_models, run_command, save_config, setup_console, stream_chat,
)
from jarvis_voice import MicrophoneLock, Speaker, VoiceError, after_wake_word, is_standby, listen

HISTORY = 10  # earlier messages sent along with a question

GREY, RED, GREEN, YELLOW = "\033[90m", "\033[1;31m", "\033[1;32m", "\033[1;33m"
BLUE, CYAN, RESET = "\033[1;34m", "\033[1;36m", "\033[0m"
NAME = f"{BLUE}Jarvis:{RESET} "

HELP = """
  /voice          speak through the microphone (say 'stop' to end)
  /wake           listen for the word 'Jarvis' while you type (on/off)
  /mute           read answers aloud (on/off)
  /online         better voice and listening over the internet (on/off)
  /model          show or change the model: /model, /model <name>,
                  /model local <name>, /model nvidia <name>
  /apikey         save an NVIDIA API key (only for NVIDIA cloud models)
  /godmode        ask several models and keep the best answer (on/off)
  /agency         let three roles work on the task (on/off)
  /remember DIR   let Jarvis search the text files in a folder
  /clear          forget this conversation
  /status         show the settings
  /help, /exit
"""


class ThoughtPrinter:
    """Prints a streamed answer and shows the model's thinking in grey.

    A tag such as <think> can arrive in pieces, so a possible start of a tag
    is held back until it is clear what it is.
    """

    TAGS = ("<think>", "</think>")

    def __init__(self, write=lambda text: print(text, end="", flush=True)):
        self.write = write
        self.text = ""      # the answer without the thinking
        self._wait = ""
        self._thinking = False

    def feed(self, piece):
        self._wait += piece
        while True:
            tag = self.TAGS[self._thinking]
            index = self._wait.find(tag)
            if index < 0:
                break
            self._show(self._wait[:index])
            self._wait = self._wait[index + len(tag):]
            self._thinking = not self._thinking
            self.write(f"{GREY}[thinking] " if self._thinking else f"{RESET}\n")
        keep = next((n for n in range(len(tag) - 1, 0, -1) if self._wait.endswith(tag[:n])), 0)
        cut = len(self._wait) - keep
        self._show(self._wait[:cut])
        self._wait = self._wait[cut:]

    def finish(self):
        self._show(self._wait)
        self._wait = ""
        if self._thinking:
            self.write(RESET)

    def _show(self, text):
        if text:
            self.write(text)
            if not self._thinking:
                self.text += text


class SentenceReader:
    """Hands finished sentences to the voice while the answer still arrives."""

    END = re.compile(r"(?<=[.!?])\s+|\n+")

    def __init__(self, say):
        self.say = say
        self._wait = ""

    def feed(self, text, last=False):
        self._wait += text
        while self._wait.count("```") >= 2:
            before, _, self._wait = self._wait.split("```", 2)
            self._sentences(before, True)
            self.say("here is the code, Sir.")
        before, fence, code = self._wait.partition("```")
        if not fence:
            self._wait = self._sentences(before, last)
            return
        self._sentences(before, True)
        self._wait = fence + code
        if last:  # the answer ended inside a code block
            self.say("here is the code, Sir.")

    def _sentences(self, text, last):
        *done, rest = self.END.split(text)
        if last:
            done, rest = [*done, rest], ""
        for sentence in done:
            if sentence.strip():
                self.say(sentence)
        return rest


class WakeListener:
    """Waits for the word 'Jarvis' in the background while the user can type."""

    def __init__(self, config, events):
        self.config, self.events = config, events
        self.running = threading.Event()
        self.idle = threading.Event()
        self.idle.set()
        threading.Thread(target=self._work, daemon=True).start()

    def start(self):
        self.running.set()

    def pause(self):
        self.running.clear()
        self.idle.wait(timeout=30)

    def _work(self):
        while True:
            self.running.wait()
            self.idle.clear()
            try:
                text = listen(self.config, wait=60, limit=8, silence=0.8,
                              should_stop=lambda: not self.running.is_set())
                request = after_wake_word(text)
                if request is not None and self.running.is_set():
                    self.running.clear()
                    self.events.put(("wake", request))
            except VoiceError as err:
                self.running.clear()
                self.events.put(("broken", str(err)))
            finally:
                self.idle.set()


class Chat:
    def __init__(self, mute=False):
        self.config = load_config()
        self.speaker = Speaker(self.config, enabled=not mute)
        self.microphone = MicrophoneLock()
        self.events = queue.Queue()
        self.history = []
        self.mode = None        # None, "god" or "agency"
        self.voice = False      # speaking instead of typing
        self.wake = None        # WakeListener, when switched on
        self.waiting = False    # a background input() is still open

    # ── Output ──────────────────────────────────────────────

    def tell(self, text):
        print(f"{NAME}{text}\n")
        self.speaker.say(text)

    def fail(self, text):
        print(f"{RED}{text}{RESET}\n")
        if self.voice:
            self.speaker.say(text)

    # ── Input ───────────────────────────────────────────────

    def read_line(self):
        prompt = f"{CYAN}Sir (Type):{RESET} "
        if not self.wake and not self.waiting:
            return input(prompt).strip()

        # With the wake word on, the keyboard is read in the background,
        # so that a spoken 'Jarvis' can interrupt it.
        if not self.waiting:
            self.waiting = True
            threading.Thread(target=self._read_in_background, args=(prompt,), daemon=True).start()
        if self.wake:
            self.wake.start()
        while True:
            try:
                kind, value = self.events.get(timeout=0.3)
            except queue.Empty:
                continue
            if kind == "line":
                self.waiting = False
                if self.wake:
                    self.wake.pause()
                return value
            if kind == "end":
                self.waiting = False
                raise EOFError
            print()
            if kind == "broken":
                self.wake = None
                self.microphone.release()
                self.fail(value)
            elif kind == "wake":
                self.start_voice()
                if not value:
                    self.tell("Yes, Sir?")
                return value

    def _read_in_background(self, prompt):
        try:
            self.events.put(("line", input(prompt).strip()))
        except (EOFError, KeyboardInterrupt):
            self.events.put(("end", ""))

    def start_voice(self):
        self.voice = True
        self.microphone.take()

    def stop_voice(self):
        self.voice = False
        if not self.wake:
            self.microphone.release()
        self.tell("Going on standby, Sir.")
        self.speaker.wait()

    def hear(self):
        """Returns spoken text, or '' after going back to the keyboard."""
        self.speaker.wait()
        print(f"{YELLOW}[Listening... Speak now, Sir]{RESET}")
        try:
            text = listen(self.config)
        except VoiceError as err:
            self.fail(str(err))
            text = ""
        if not text or is_standby(text):
            self.stop_voice()
            return ""
        print(f"{CYAN}Sir (Voice):{RESET} {text}")
        return text

    # ── Commands ────────────────────────────────────────────

    def command(self, line):
        """Handles a line that starts with '/'. Returns False to leave."""
        name, _, rest = line.partition(" ")
        name, rest = name.lower(), rest.strip()
        if name in ("/exit", "/quit", "/bye"):
            return False
        if name in ("/voice", "/v"):
            self.start_voice()
            if self.config["online_speech"]:
                print(f"{GREY}Online speech is on: your speech is sent to Google.{RESET}")
            self.tell("Yes, Sir?")
        elif name == "/wake":
            self.toggle_wake()
        elif name == "/mute":
            self.speaker.cancel()
            self.speaker.enabled = not self.speaker.enabled
            self.tell(f"Reading aloud is {'on' if self.speaker.enabled else 'off'}, Sir.")
        elif name == "/online":
            self.toggle_online()
        elif name in ("/godmode", "/agency"):
            mode = "god" if name == "/godmode" else "agency"
            self.mode = None if self.mode == mode else mode
            title = "God mode" if mode == "god" else "Agency mode"
            self.tell(f"{title} is {'on' if self.mode else 'off'}, Sir.")
        elif name == "/model":
            self.model_command(rest)
        elif name == "/apikey":
            self.set_key(rest)
        elif name == "/remember":
            self.remember(rest)
        elif name == "/clear":
            self.history.clear()
            self.tell("I have forgotten this conversation, Sir.")
        elif name == "/status":
            self.status()
        elif name in ("/help", "/?"):
            print(HELP)
        else:
            self.fail(f"Unknown command '{name}'. Type /help to see all commands.")
        return True

    def toggle_wake(self):
        if self.wake:
            self.wake.pause()
            self.wake = None
            self.microphone.release()
            return self.tell("The wake word is off, Sir.")
        self.wake = WakeListener(self.config, self.events)
        self.microphone.take()
        if self.config["online_speech"]:
            print(f"{YELLOW}Online speech is on: everything the microphone hears is sent to Google.{RESET}")
        self.tell("The wake word is on. Say Jarvis at any time, Sir.")
        return self.speaker.wait()

    def toggle_online(self):
        self.config["online_speech"] = not self.config["online_speech"]
        self.save()
        if self.config["online_speech"]:
            print(f"{YELLOW}From now on, answers are sent to Microsoft for the voice "
                  f"and your speech is sent to Google.{RESET}")
            self.tell("Online speech is on, Sir.")
        else:
            self.tell("Online speech is off. Voice stays on this computer, Sir.")

    def save(self):
        try:
            save_config(self.config)
        except OSError as err:
            self.fail(f"I could not save the settings: {err}")

    def use_model(self, provider, model):
        self.config.update(provider=provider, model=model)
        self.save()
        place = "NVIDIA's cloud" if provider == "nvidia" else "Ollama"
        self.tell(f"Switched to {model} on {place}, Sir.")
        if provider == "nvidia" and not nvidia_key(self.config):
            print(f"{YELLOW}This needs an NVIDIA API key. Set it with /apikey.{RESET}\n")

    def model_command(self, rest):
        words = rest.split()
        if len(words) == 2 and words[0].lower() in ("local", "ollama", "nvidia"):
            return self.use_model("nvidia" if words[0].lower() == "nvidia" else "ollama", words[1])

        local = sorted(local_models(self.config))
        cloud = nvidia_models() if nvidia_key(self.config) else []
        choices = [("ollama", m) for m in local] + [("nvidia", m) for m in cloud]
        if len(words) == 1:
            wanted = words[0].lower()
            if wanted == "local":
                model = DEFAULT_MODEL if DEFAULT_MODEL in local or not local else local[0]
                return self.use_model("ollama", model)
            exact = [c for c in choices if c[1].lower() == wanted]
            short = [c for c in choices if wanted in (c[1].lower().split(":")[0], c[1].lower().split("/")[-1])]
            if exact or short:
                return self.use_model(*(exact or short)[0])
            return self.fail(f"I do not have a model '{words[0]}'. Type /model to see the list.")
        if words:
            return self.fail("Use /model, /model <name>, /model local <name> or /model nvidia <name>.")
        return self.choose_model(choices)

    def choose_model(self, choices):
        if not choices:
            return self.fail("I found no models. Is Ollama running? "
                             f"Install one with: ollama pull {DEFAULT_MODEL}")
        print()
        for number, (provider, model) in enumerate(choices, 1):
            place = "NVIDIA cloud" if provider == "nvidia" else \
                "Ollama cloud" if is_cloud_model(model) else "this computer"
            active = (provider, model) == (self.config["provider"], self.config["model"])
            mark = f" {GREEN}[active]{RESET}" if active else ""
            print(f"  [{number}] {CYAN}{model}{RESET} ({place}){mark}")
        try:
            answer = input(f"\n{CYAN}Number (Enter to keep the current model):{RESET} ").strip()
        except (EOFError, KeyboardInterrupt):
            answer = ""
        if not answer:
            return print()
        if answer.isdigit() and 1 <= int(answer) <= len(choices):
            return self.use_model(*choices[int(answer) - 1])
        return self.fail("That number is not in the list.")

    def set_key(self, key):
        if not key:
            try:
                key = getpass.getpass("NVIDIA API key (not shown while typing): ").strip()
            except (EOFError, KeyboardInterrupt):
                key = ""
        if not key:
            return self.fail("No key entered.")
        self.config["nvidia_api_key"] = key
        self.save()
        return self.tell("The NVIDIA API key is saved, Sir.")

    def remember(self, folder):
        if not folder:
            return self.fail("Use /remember <folder>.")
        try:
            files, _ = jarvis_memory.index_folder(folder.strip("\"'"))
        except OSError as err:
            return self.fail(str(err))
        return self.tell(f"I have stored {files} files, Sir.")

    def status(self):
        key = "none"
        if nvidia_key(self.config):
            key = "saved" if self.config["nvidia_api_key"] else "from the environment"
        print(f"""
  Provider:       {self.config['provider']}
  Model:          {self.config['model']}
  Ollama:         {self.config['ollama_url']}
  NVIDIA key:     {key}
  Online speech:  {'on (Microsoft and Google)' if self.config['online_speech'] else 'off'}
  Wake word:      {'on' if self.wake else 'off'}
  Special mode:   {self.mode or 'off'}
""")

    # ── Questions ───────────────────────────────────────────

    def question(self, text):
        self.speaker.cancel()
        reply = run_command(text)
        if reply:
            return self.tell(reply)

        system = SYSTEM_PROMPT
        context = jarvis_memory.query_memory(text)
        if context:
            system += f"\n\nNotes from the user's own files. Use them if they help:\n{context}"

        try:
            if self.mode:
                print()
                run = jarvis_agency.god_mode_generate if self.mode == "god" else jarvis_agency.agency_workflow
                answer = run(text, system, self.config)
                self.tell(answer)
            else:
                answer = self.stream(text, system)
        except AIError as err:
            print()
            return self.fail(str(err))
        except KeyboardInterrupt:
            self.speaker.cancel()
            return print(f"{RESET}\n{GREY}[stopped]{RESET}\n")
        if answer:
            self.history += [{"role": "user", "content": text}, {"role": "assistant", "content": answer}]
            self.history = self.history[-HISTORY:]
        return None

    def stream(self, text, system):
        messages = [{"role": "system", "content": system}, *self.history, {"role": "user", "content": text}]
        printer, reader = ThoughtPrinter(), SentenceReader(self.speaker.say)
        print(NAME, end="", flush=True)
        read = 0
        try:
            for piece in stream_chat(messages, self.config):
                printer.feed(piece)
                reader.feed(printer.text[read:])
                read = len(printer.text)
        finally:
            printer.finish()
        reader.feed(printer.text[read:], last=True)
        print("\n")
        return clean_response(printer.text)

    # ── Main loop ───────────────────────────────────────────

    def run(self):
        print("=" * 58)
        print("      J.A.R.V.I.S.  -  type a message, or /help")
        print("=" * 58)
        self.tell("At your service, Sir. What can I help you with today?")
        try:
            while True:
                text = self.hear() if self.voice else self.read_line()
                if text.startswith("/"):
                    if not self.command(text):
                        break
                elif text:
                    self.question(text)
        except (EOFError, KeyboardInterrupt):
            print()
        finally:
            if self.wake:
                self.wake.pause()
            self.microphone.release()
        self.speaker.cancel()
        self.tell("Powering down. Have a good day, Sir.")
        self.speaker.wait()


def main():
    setup_console()
    chat = Chat(mute="--mute" in sys.argv[1:])
    chat.run()
    if chat.waiting:
        # A background input() is still open and would block a normal exit.
        sys.stdout.flush()
        os._exit(0)


if __name__ == "__main__":
    main()

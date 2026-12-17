"""Voice for J.A.R.V.I.S.: speaking and listening.

By default both run on this computer:
  speaking   the voice of the operating system (Linux needs espeak-ng)
  listening  faster-whisper (pip install -r requirements-voice.txt)

With "online_speech" switched on, answers go to a Microsoft voice (edge-tts)
and recorded speech goes to Google. Nothing is sent anywhere before that.
"""

import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from jarvis_core import SYSTEM, data_dir, speakable

SAMPLE_RATE = 16000
BLOCK = 1600  # 0.1 seconds
EDGE_VOICE = "en-GB-RyanNeural"
WHISPER_MODEL = os.environ.get("JARVIS_WHISPER_MODEL", "base.en")
WAKE_WORD = re.compile(r"\bjar(?:vis|ves|vez|viz)\b", re.IGNORECASE)
STANDBY = {"stop", "go to sleep", "standby", "stand by", "goodbye", "dismissed", "cancel",
           "thank you", "that is all", "that's all"}


class VoiceError(Exception):
    """Voice does not work here. The message is written for the user."""


# ── Speaking ────────────────────────────────────────────────

# The text goes in through stdin, so it can never be read as a command.
_WINDOWS_VOICE = (
    "[Console]::InputEncoding=[Text.Encoding]::UTF8;"
    "Add-Type -AssemblyName System.Speech;"
    "$v=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
    "try{$v.SelectVoiceByHints('Male')}catch{};"
    "$v.Speak([Console]::In.ReadToEnd())"
)
_WINDOWS_PLAY = (
    "Add-Type -AssemblyName PresentationCore;"
    "$p=New-Object System.Windows.Media.MediaPlayer;"
    "$p.Open([Uri]$env:JARVIS_AUDIO);"
    "for($i=0;$i -lt 50 -and -not $p.NaturalDuration.HasTimeSpan;$i++){Start-Sleep -Milliseconds 100};"
    "if(-not $p.NaturalDuration.HasTimeSpan){exit 1};"
    "$p.Play();Start-Sleep -Milliseconds ($p.NaturalDuration.TimeSpan.TotalMilliseconds+200)"
)


def _powershell(script):
    return ["powershell", "-NoProfile", "-NonInteractive", "-Command", script]


def offline_voice_command():
    """The command that reads stdin aloud, or None when there is no voice."""
    if SYSTEM == "Windows":
        return _powershell(_WINDOWS_VOICE)
    if SYSTEM == "Darwin":
        return ["say"]
    for name in ("espeak-ng", "espeak"):
        if shutil.which(name):
            return [name, "-v", "en+m3", "-s", "165", "-p", "45", "--stdin"]
    return None


def player_command(path):
    """The command that plays an MP3 file, or None."""
    if SYSTEM == "Windows":
        return _powershell(_WINDOWS_PLAY)
    if SYSTEM == "Darwin":
        return ["afplay", path]
    players = (["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"], ["mpg123", "-q"], ["mpv", "--no-video"])
    for command in players:
        if shutil.which(command[0]):
            return [*command, path]
    return None


class Speaker:
    """Reads texts aloud one after another in the background."""

    def __init__(self, config, enabled=True):
        self.config = config
        self.enabled = enabled
        self._queue = queue.Queue()
        self._process = None
        self._lock = threading.Lock()
        self._round = 0  # goes up with every cancel, so old texts are skipped
        threading.Thread(target=self._work, daemon=True).start()

    def say(self, text):
        text = speakable(text)
        if self.enabled and text:
            self._queue.put((self._round, text))

    def wait(self):
        """Waits until everything has been read aloud."""
        self._queue.join()

    def cancel(self):
        """Stops talking and forgets what is still waiting."""
        with self._lock:
            self._round += 1
            if self._process and self._process.poll() is None:
                self._process.kill()

    def _work(self):
        while True:
            number, text = self._queue.get()
            try:
                if number == self._round:
                    self._speak(text, number)
            except (OSError, ValueError, subprocess.SubprocessError):
                pass  # no working voice: the text is still on the screen
            finally:
                self._queue.task_done()

    def _run(self, command, number, text="", env=None, timeout=300):
        with self._lock:
            if number != self._round:
                return False
            process = self._process = subprocess.Popen(
                command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                env={**os.environ, **(env or {})})
        try:
            process.communicate(text.encode("utf-8"), timeout=timeout)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
        return process.returncode == 0

    def _speak(self, text, number):
        if self.config.get("online_speech") and self._speak_online(text, number):
            return
        command = offline_voice_command()
        if command:
            self._run(command, number, text)

    def _speak_online(self, text, number):
        """Returns True when the text was read (or cancelled)."""
        edge = shutil.which("edge-tts")
        command = [edge] if edge else [sys.executable, "-m", "edge_tts"]
        handle, path = tempfile.mkstemp(prefix="jarvis_", suffix=".mp3")
        os.close(handle)
        try:
            player = player_command(path)
            made = player and self._run(
                [*command, "--voice", EDGE_VOICE, "--file", "-", "--write-media", path],
                number, text, timeout=30)
            if not made or not os.path.getsize(path):
                return number != self._round
            return self._run(player, number, env={"JARVIS_AUDIO": path}) or number != self._round
        finally:
            try:
                os.remove(path)
            except OSError:
                pass


# ── Listening ───────────────────────────────────────────────

@contextmanager
def quiet_stderr():
    """Hides the messages sound libraries print on Linux."""
    try:
        fd = sys.stderr.fileno()
    except (AttributeError, OSError, ValueError):
        fd = None
    if fd is None:
        yield
        return
    saved = os.dup(fd)
    null = os.open(os.devnull, os.O_WRONLY)
    try:
        os.dup2(null, fd)
        yield
    finally:
        os.dup2(saved, fd)
        os.close(saved)
        os.close(null)


def _import_sounddevice():
    try:
        with quiet_stderr():
            import numpy  # noqa: F401  (sounddevice needs it for recordings)
            import sounddevice
        return sounddevice
    except (ImportError, OSError) as err:
        raise VoiceError("The microphone needs extra packages, Sir. "
                         "Run: pip install -r requirements-voice.txt") from err


def collect_speech(blocks, wait=8.0, limit=25.0, silence=1.5, calibrate=5):
    """Takes sound blocks (0.1 s each) and returns one spoken phrase, or None.

    wait: seconds to wait for speech. silence: pause that ends the phrase.
    """
    import numpy
    first, levels, before, phrase = [], [], [], []
    quiet = waited = threshold = 0
    for block in blocks:
        level = float(numpy.sqrt(numpy.mean(numpy.square(block))))
        if not threshold:
            first.append(block)
            levels.append(level)
            if len(first) == calibrate:
                # The quietest moment is the room, so a word at the start does not raise the bar.
                threshold = max(min(levels) * 3, 0.008)
                if max(levels) >= threshold:
                    phrase = first
                else:
                    before = first
        elif phrase:
            phrase.append(block)
            quiet = quiet + 1 if level < threshold else 0
            if quiet >= silence * 10 or len(phrase) >= limit * 10:
                break
        elif level >= threshold:
            phrase = [*before[-3:], block]
        else:
            before = [*before[-3:], block]
            waited += 1
            if waited >= wait * 10:
                return None
    return numpy.concatenate(phrase) if phrase else None


def record(wait=8.0, limit=25.0, silence=1.5, should_stop=lambda: False):
    """Records one phrase from the microphone. Returns None when nobody spoke."""
    sounddevice = _import_sounddevice()
    sounds = queue.Queue()

    def blocks():
        while not should_stop():
            try:
                yield sounds.get(timeout=3)
            except queue.Empty as err:
                raise VoiceError("The microphone gives no sound, Sir.") from err

    try:
        with quiet_stderr():
            stream = sounddevice.InputStream(
                samplerate=SAMPLE_RATE, channels=1, dtype="float32", blocksize=BLOCK,
                callback=lambda data, *_: sounds.put(data[:, 0].copy()))
            stream.start()
        try:
            audio = collect_speech(blocks(), wait, limit, silence)
        finally:
            stream.close()
    except (sounddevice.PortAudioError, ValueError) as err:
        raise VoiceError("I could not open the microphone, Sir. Please check the sound settings.") from err
    return None if should_stop() else audio


_whisper = None


def _transcribe_offline(audio):
    global _whisper
    if _whisper is None:
        try:
            from faster_whisper import WhisperModel
        except ImportError as err:
            raise VoiceError("Offline listening needs extra packages, Sir. "
                             "Run: pip install -r requirements-voice.txt") from err
        options = {"device": "cpu", "compute_type": "int8", "download_root": str(data_dir() / "whisper")}
        try:
            _whisper = WhisperModel(WHISPER_MODEL, local_files_only=True, **options)
        except Exception:  # not downloaded yet
            print(f"[Downloading the listening model '{WHISPER_MODEL}' (only once)...]")
            try:
                _whisper = WhisperModel(WHISPER_MODEL, **options)
            except Exception as err:
                raise VoiceError("I could not download the listening model, Sir. "
                                 "Please check the internet connection.") from err
    segments, _ = _whisper.transcribe(audio, language="en", vad_filter=True)
    return " ".join(segment.text.strip() for segment in segments)


def _transcribe_online(audio):
    try:
        import speech_recognition as sr
    except ImportError as err:
        raise VoiceError("Online listening needs extra packages, Sir. "
                         "Run: pip install -r requirements-voice.txt") from err
    pcm = (audio.clip(-1, 1) * 32767).astype("int16").tobytes()
    try:
        return sr.Recognizer().recognize_google(sr.AudioData(pcm, SAMPLE_RATE, 2))
    except sr.UnknownValueError:
        return ""
    except sr.RequestError as err:
        raise VoiceError("I could not reach Google's speech service, Sir.") from err


def transcribe(audio, config):
    """Turns recorded speech into text. Returns '' when nothing was understood."""
    text = _transcribe_online(audio) if config.get("online_speech") else _transcribe_offline(audio)
    return text.strip()


def listen(config, **options):
    """Records one phrase and returns its text, or ''."""
    audio = record(**options)
    return "" if audio is None else transcribe(audio, config)


def after_wake_word(text):
    """Returns what follows 'Jarvis', or None when the word was not said."""
    match = WAKE_WORD.search(text)
    return text[match.end():].strip(" ,.!?") if match else None


def is_standby(text):
    return text.lower().strip(" ?,.!") in STANDBY


# ── One microphone, two programs ────────────────────────────

class MicrophoneLock:
    """Lets the chat take the microphone while jarvis.py runs in the background."""

    def __init__(self):
        self.path = Path(data_dir()) / "microphone.lock"

    def take(self):
        self.path.write_text(str(os.getpid()), encoding="utf-8")

    def release(self):
        if self._owner() == os.getpid():
            self.path.unlink(missing_ok=True)

    def _owner(self):
        try:
            return int(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def taken_by_other(self):
        import psutil
        owner = self._owner()
        return owner not in (None, os.getpid()) and psutil.pid_exists(owner)

    def wait_until_free(self):
        while self.taken_by_other():
            time.sleep(1)

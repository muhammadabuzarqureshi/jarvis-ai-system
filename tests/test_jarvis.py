import contextlib
import io
import json
import os
import re
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(Path(__file__).parent)]

import jarvis
import jarvis_agency
import jarvis_chat
import jarvis_core as core
import jarvis_memory as memory
import jarvis_voice as voice
from fake_ollama import FakeOllama


class Base(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        patch = mock.patch.dict(os.environ, {"JARVIS_HOME": str(self.home / "home")})
        patch.start()
        self.addCleanup(patch.stop)
        os.environ.pop("NVIDIA_API_KEY", None)
        self.ollama = FakeOllama()
        self.addCleanup(self.ollama.close)
        self.config = {**core.DEFAULT_CONFIG, "model": "alpha:1b", "ollama_url": self.ollama.url}


class Commands(unittest.TestCase):
    def test_questions_go_to_the_ai(self):
        for text in ["Write a timer app", "explain runtime errors", "what is time complexity",
                     "how do I open firefox from Python", "open code review guidelines",
                     "what time is it in Tokyo", "google", "check system design of this app",
                     "what is the date format in SQL", "best time to visit Berlin"]:
            self.assertIsNone(core.match_command(text)[0], text)

    def test_commands(self):
        for text, name in [("What time is it?", "time"), ("what's the time", "time"), ("What\u2019s the date?", "time"),
                           ("Jarvis, what is the time please", "time"), ("what day is it today", "time"),
                           ("Open Firefox", "browser"), ("please open the browser", "browser"),
                           ("open vs code, sir", "code"), ("open terminal", "terminal"),
                           ("check cpu", "stats"), ("System status.", "stats"), ("check my system", "stats")]:
            self.assertEqual(core.match_command(text)[0], name, text)

    def test_search_is_encoded(self):
        with mock.patch("webbrowser.open", return_value=True) as opened:
            self.assertIn("Searching", core.run_command("search the web for C++ & Rust"))
        self.assertEqual(opened.call_args[0][0], "https://www.google.com/search?q=C%2B%2B+%26+Rust")

    def test_time_and_stats_answers(self):
        self.assertIn("It is currently", core.run_command("what time is it"))
        self.assertIn("percent", core.run_command("check cpu"))


class Text(unittest.TestCase):
    def test_clean_response(self):
        self.assertEqual(core.clean_response("<think>a\nb</think>\nHi"), "Hi")
        self.assertEqual(core.clean_response("Hi<think>cut off"), "Hi")

    def test_speakable(self):
        self.assertEqual(core.speakable("**Yes**\n```py\nx = 1\n```\nDone."), "Yes here is the code, Sir. Done.")

    def test_thinking_tags_in_pieces(self):
        shown = []
        printer = jarvis_chat.ThoughtPrinter(shown.append)
        for char in "<think>plan</think>1 < 2 is true":
            printer.feed(char)
        printer.finish()
        self.assertEqual(printer.text, "1 < 2 is true")
        self.assertIn("plan", "".join(shown))

    def test_sentences_and_code(self):
        for size in (1, 2, 5, 1000):
            said = []
            reader = jarvis_chat.SentenceReader(said.append)
            text = "First one. Version 3.5 is here.\n```py\nx = 1. y\n```\nLast one"
            for start in range(0, len(text), size):
                reader.feed(text[start:start + size])
            reader.feed("", last=True)
            self.assertEqual([s.strip() for s in said],
                             ["First one.", "Version 3.5 is here.", "here is the code, Sir.", "Last one"], size)


class Config(Base):
    def test_round_trip_outside_the_code_folder(self):
        core.save_config({**self.config, "nvidia_api_key": "abc"})
        self.assertEqual(core.load_config()["nvidia_api_key"], "abc")
        self.assertNotIn(ROOT, core.config_path().resolve().parents)
        if os.name != "nt":
            self.assertEqual(core.config_path().stat().st_mode & 0o777, 0o600)

    def test_broken_file(self):
        core.config_path().write_text("{oops")
        self.assertEqual(core.load_config(), core.DEFAULT_CONFIG)


class Ai(Base):
    def test_answer(self):
        self.ollama.reply = lambda body: "<think>hm</think>Yes, Sir."
        self.assertEqual(core.ask("Hi", self.config), "Yes, Sir.")
        path, body = self.ollama.requests[0]
        self.assertEqual(path, "/api/chat")
        self.assertEqual([m["role"] for m in body["messages"]], ["system", "user"])

    def test_missing_model_and_no_server(self):
        with self.assertRaisesRegex(core.AIError, "ollama pull gone:1b"):
            core.ask("Hi", {**self.config, "model": "gone:1b"})
        with self.assertRaisesRegex(core.AIError, "cannot reach Ollama"):
            core.ask("Hi", {**self.config, "ollama_url": "http://127.0.0.1:9"})

    def test_nvidia_needs_a_key(self):
        with self.assertRaisesRegex(core.AIError, "API key"):
            core.ask("Hi", {**self.config, "provider": "nvidia"})

    def test_nvidia_stream(self):
        seen = {}

        class Reply:
            status_code = 200
            __enter__ = lambda self: self
            __exit__ = lambda self, *_: None

            def iter_lines(self):
                return [b'data: {"choices":[{"delta":{"role":"assistant","content":null}}]}', b"",
                        b'data: {"choices":[{"delta":{"content":"Good day"}}]}', b'data: {"choices":[]}',
                        b"data: [DONE]"]

        def post(url, **options):
            seen.update(options, url=url)
            return Reply()

        with mock.patch("requests.post", post):
            text = core.ask("Hi", {**self.config, "provider": "nvidia", "nvidia_api_key": "k"})
        self.assertEqual(text, "Good day")
        self.assertEqual(seen["headers"]["Authorization"], "Bearer k")

    def test_prompt_is_honest(self):
        self.assertNotRegex(core.SYSTEM_PROMPT, "refus|warning")


class Agency(Base):
    def run_quietly(self, function, *args):
        with contextlib.redirect_stdout(io.StringIO()):
            return function(*args)

    def test_god_mode_stays_local_even_with_a_key(self):
        def reply(body):
            if "impartial judge" in body["messages"][0]["content"]:
                number = re.search(r"--- ANSWER (\d) ---\nfrom beta:2b", body["messages"][1]["content"])[1]
                return f"Answer {number}."
            return "from " + body["model"]

        self.ollama.reply = reply
        real_post = core.requests.post

        def post(url, **options):
            self.assertTrue(url.startswith(self.ollama.url), url)
            return real_post(url, **options)

        with mock.patch("requests.post", post):
            answer = self.run_quietly(jarvis_agency.god_mode_generate, "Hi", core.SYSTEM_PROMPT,
                                      {**self.config, "nvidia_api_key": "k"})
        self.assertEqual(answer, "from beta:2b")

    def test_cloud_models_are_not_used_for_a_local_choice(self):
        self.ollama.models = ["alpha:1b", "big:cloud", "big:120b-cloud"]
        self.assertEqual(jarvis_agency.pick_competitors(self.config), [("alpha:1b", 0.2), ("alpha:1b", 0.9)])

    def test_god_mode_without_server(self):
        with self.assertRaises(core.AIError):
            self.run_quietly(jarvis_agency.god_mode_generate, "Hi", "", {**self.config, "ollama_url": "http://127.0.0.1:9"})

    def test_agency(self):
        self.ollama.reply = lambda body: "FINAL" if "department reports" in body["messages"][1]["content"] else "report"
        self.assertEqual(self.run_quietly(jarvis_agency.agency_workflow, "Hi", "", self.config), "FINAL")
        self.assertEqual(len(self.ollama.requests), 4)


class Memory(Base):
    def test_store_search_refresh_clear(self):
        docs = self.home / "notes"
        (docs / ".git").mkdir(parents=True)
        (docs / "boat.md").write_text("The boat is called Aurora and lies in Hamburg.")
        (docs / "long.txt").write_text("filler text " * 300 + "The treasure is under the oak.")
        (docs / "my_password.txt").write_text("boat code 1234")
        (docs / ".git" / "x.md").write_text("boat in git")
        self.assertEqual(memory.query_memory("boat"), "")
        self.assertEqual(memory.index_folder(docs)[0], 2)
        self.assertIn("Aurora", memory.query_memory("What is my boat's name?"))
        self.assertIn("oak", memory.query_memory("where is the treasure"))
        self.assertEqual(memory.query_memory("what is the"), "")
        self.assertEqual(memory.query_memory('"; DROP TABLE memory; --'), "")
        (docs / "boat.md").write_text("The boat was sold.")
        memory.index_folder(docs)
        self.assertNotIn("Aurora", memory.query_memory("boat"))
        self.assertEqual(memory.list_folders()[0][1], 2)
        memory.clear()
        self.assertEqual(memory.query_memory("boat"), "")


class Voice(Base):
    def test_stderr_guard_passes_errors_on(self):
        with self.assertRaises(TimeoutError):
            with voice.quiet_stderr():
                raise TimeoutError
        before = os.dup(2)
        os.close(before)
        for _ in range(20):
            with voice.quiet_stderr():
                pass
        after = os.dup(2)
        os.close(after)
        self.assertEqual(before, after)  # no file handles left open

    def test_wake_word_and_standby(self):
        self.assertEqual(voice.after_wake_word("Hey Jarvis, what time is it?"), "what time is it")
        self.assertEqual(voice.after_wake_word("Jarvis."), "")
        self.assertIsNone(voice.after_wake_word("service"))
        self.assertTrue(voice.is_standby("That's all."))
        self.assertFalse(voice.is_standby("stop the music"))

    def test_offline_by_default(self):
        self.assertFalse(core.DEFAULT_CONFIG["online_speech"])
        started = []

        class Process:
            returncode = 0

            def __init__(self, command, **_):
                started.append(command)

            def communicate(self, *_, **__):
                pass

            def poll(self):
                return 0

        with mock.patch("subprocess.Popen", Process), mock.patch("shutil.which", lambda name: name):
            speaker = voice.Speaker(self.config)
            speaker.say("Hello $(calc) `x`")
            speaker.wait()
        self.assertEqual(len(started), 1)
        self.assertNotIn("edge", " ".join(started[0]))
        self.assertNotIn("calc", " ".join(started[0]))  # the text is never part of the command

    def test_cancel_skips_waiting_texts(self):
        said, gate = [], threading.Event()
        with mock.patch.object(voice.Speaker, "_speak", lambda self, text, number: (gate.wait(5), said.append(text))):
            speaker = voice.Speaker(self.config)
            for text in ("one", "two", "three"):
                speaker.say(text)
            while speaker._queue.qsize() > 2:
                pass
            speaker.cancel()
            speaker.say("four")
            gate.set()
            speaker.wait()
        self.assertEqual(said, ["one", "four"])

    def test_phrase_detection(self):
        try:
            import numpy
        except ImportError:
            self.skipTest("numpy is not installed")
        quiet = lambda n: [numpy.full(voice.BLOCK, 0.001, "float32")] * n
        loud = lambda n: [numpy.full(voice.BLOCK, 0.2, "float32")] * n
        length = lambda blocks, **o: len(voice.collect_speech(blocks, **o)) / voice.BLOCK
        self.assertIsNone(voice.collect_speech(quiet(200), wait=8))
        self.assertEqual(length(quiet(20) + loud(10) + quiet(40)), 3 + 10 + 15)
        self.assertEqual(length(quiet(20) + loud(10) + quiet(5) + loud(10) + quiet(40)), 3 + 25 + 15)
        self.assertEqual(length(quiet(2) + loud(10) + quiet(40)), 2 + 10 + 15)   # speaks at once
        self.assertEqual(length(quiet(20) + loud(900), limit=5), 50)

    def test_microphone_lock(self):
        lock = voice.MicrophoneLock()
        self.assertFalse(lock.taken_by_other())
        lock.path.write_text(str(os.getppid()))
        self.assertTrue(lock.taken_by_other())
        lock.release()                       # not ours, so it stays
        self.assertTrue(lock.path.exists())
        lock.path.write_text("999999999")    # that program has crashed
        self.assertFalse(lock.taken_by_other())
        lock.take()
        lock.release()
        self.assertFalse(lock.path.exists())


class Programs(Base):
    def chat(self, *lines):
        core.save_config(self.config)
        out = io.StringIO()
        with mock.patch("builtins.input", side_effect=[*lines, EOFError]), contextlib.redirect_stdout(out):
            jarvis_chat.Chat(mute=True).run()
        return out.getvalue()

    def test_conversation_with_history(self):
        out = self.chat("Write a timer app", "And now in Rust")
        self.assertIn("Hello, Sir.", out)
        second = self.ollama.requests[1][1]["messages"]
        self.assertEqual([m["content"] for m in second[1:]], ["Write a timer app", "Hello, Sir.", "And now in Rust"])

    def test_models(self):
        out = self.chat("/model", "2", "/status", "/model nope", "/model ALPHA")
        self.assertIn("Switched to beta:2b", out)
        self.assertIn("Model:          beta:2b", out)
        self.assertIn("do not have a model 'nope'", out)
        self.assertEqual(core.load_config()["model"], "alpha:1b")

    def test_key_is_never_shown(self):
        out = self.chat("/apikey nvapi-secret", "/status")
        self.assertNotIn("nvapi-secret", out)
        self.assertIn("NVIDIA key:     saved", out)

    def test_modes_errors_and_exit(self):
        self.ollama.reply = lambda body: "1"
        out = self.chat("/godmode", "Hi", "/agency", "Hi", "/agency", "/model local gone:1b", "Hi", "/nonsense",
                        "/help", "/exit", "never asked")
        self.assertIn("God mode is on", out)
        self.assertIn("Agency mode is on", out)
        self.assertIn("ollama pull gone:1b", out)
        self.assertIn("Unknown command", out)
        self.assertIn("Powering down", out)
        self.assertNotIn("never asked", json.dumps(self.ollama.requests))

    def test_wake_word_interrupts_typing(self):
        core.save_config(self.config)
        closed = threading.Event()
        heard = iter(["nothing for you", "Hey Jarvis, write a poem", "stop"])

        def listen(config, **_):
            try:
                return next(heard)
            except StopIteration:
                closed.set()
                return ""

        lines = iter(["/wake"])

        def keyboard(_):
            try:
                return next(lines)
            except StopIteration:
                closed.wait(10)
                raise EOFError from None

        out = io.StringIO()
        with mock.patch("builtins.input", keyboard), mock.patch("jarvis_chat.listen", listen), \
                contextlib.redirect_stdout(out):
            jarvis_chat.Chat(mute=True).run()
        self.assertEqual(self.ollama.requests[0][1]["messages"][-1]["content"], "write a poem")
        self.assertIn("Going on standby", out.getvalue())

    def test_background_program(self):
        core.save_config(self.config)
        heard = iter(["hello there", "Jarvis", "Write a timer app", "stop", "Jarvis, what time is it?"])

        def listen(config, **_):
            try:
                return next(heard)
            except StopIteration:
                raise voice.VoiceError("The test is over, Sir.") from None

        out = io.StringIO()
        with mock.patch("jarvis.listen", listen), mock.patch.object(voice.Speaker, "_speak"), \
                contextlib.redirect_stdout(out):
            self.assertEqual(jarvis.main(), 1)
        text = out.getvalue()
        for part in ("Yes, Sir?", "Hello, Sir.", "Going on standby", "It is currently"):
            self.assertIn(part, text)
        self.assertEqual(len(self.ollama.requests), 1)


if __name__ == "__main__":
    unittest.main()

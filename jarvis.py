"""J.A.R.V.I.S. in the background: say 'Jarvis' and speak.

    python jarvis.py
"""

import sys
import time

import jarvis_memory
from jarvis_core import AIError, SYSTEM_PROMPT, ask, load_config, run_command, setup_console
from jarvis_voice import MicrophoneLock, Speaker, VoiceError, after_wake_word, is_standby, listen

GREETINGS = {"", "hello", "hi", "hey", "yes", "ok", "okay"}


def answer(text, config):
    """Runs a system command or asks the AI."""
    reply = run_command(text)
    if reply:
        return reply
    system = SYSTEM_PROMPT + " Your answer is read aloud, so keep it short."
    context = jarvis_memory.query_memory(text)
    if context:
        system += f"\n\nNotes from the user's own files. Use them if they help:\n{context}"
    try:
        return ask(text, config, system)
    except AIError as err:
        return str(err)


def main():
    setup_console()
    config = load_config()
    speaker = Speaker(config)
    microphone = MicrophoneLock()

    def say(text):
        print(f"Jarvis: {text}")
        speaker.say(text)
        speaker.wait()      # do not listen to our own voice
        time.sleep(0.3)

    if config["online_speech"]:
        print("Online speech is on: what the microphone hears is sent to Google.")
    say("Jarvis system initialized. Standing by, Sir.")

    awake = False
    while True:
        microphone.wait_until_free()
        try:
            if not awake:
                text = listen(config, wait=60, limit=8, silence=0.8, should_stop=microphone.taken_by_other)
                request = after_wake_word(text)
                if request is None:
                    continue
                awake = True
                if request.lower() in GREETINGS:
                    say("Yes, Sir?")
                    continue
            else:
                print("[Listening...]")
                request = listen(config, wait=10)
                if not request:
                    say("Going on standby, Sir.")
                    awake = False
                    continue
        except VoiceError as err:
            say(str(err))
            return 1

        print(f"Sir: {request}")
        if is_standby(request):
            say("Going on standby, Sir.")
            awake = False
            continue
        config.update(load_config())
        say(answer(request, config))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nPowering down. Have a good day, Sir.")

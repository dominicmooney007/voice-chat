import argparse
import os
import select
import sys
import termios
import threading
import tty

from . import stt
from .audio import record
from .llm import DEFAULT_MODEL, LLM, list_installed_models
from .tts import DEFAULT_VOICE, TTS, list_installed_voices


def _read_key() -> str:
    """Block on stdin until one byte is available, return it."""
    select.select([sys.stdin], [], [])
    return sys.stdin.read(1)


def _drain_stdin() -> None:
    """Discard any pending bytes (e.g. a second SPACE before we re-arm)."""
    while select.select([sys.stdin], [], [], 0)[0]:
        sys.stdin.read(1)


def _do_turn(llm: LLM, tts: TTS) -> None:
    print("[recording... press SPACE to stop]", flush=True)
    stop = threading.Event()
    audio_holder: dict = {}

    def run():
        audio_holder["audio"] = record(stop)

    rec_thread = threading.Thread(target=run, daemon=True)
    rec_thread.start()

    while True:
        ch = _read_key()
        if ch == " ":
            break
        if ch in ("\x03", "\x1b", "q"):
            stop.set()
            rec_thread.join()
            raise KeyboardInterrupt

    stop.set()
    rec_thread.join()
    _drain_stdin()

    audio = audio_holder.get("audio")
    if audio is None or audio.size == 0:
        print("[no audio captured]", flush=True)
        return

    print("[transcribing...]", flush=True)
    text = stt.transcribe(audio)
    if not text:
        print("[no speech detected]", flush=True)
        return

    print(f"You: {text}", flush=True)
    print("Bot: ", end="", flush=True)
    for tok in llm.stream_reply(text):
        sys.stdout.write(tok)
        sys.stdout.flush()
        tts.feed(tok)
    tts.flush()
    print(flush=True)
    tts.wait_until_idle()


def _pick(label: str, installed: list[str], default: str, cli_value: str | None,
          env_var: str, missing_hint: str) -> str:
    if cli_value:
        return cli_value
    env_value = os.environ.get(env_var)
    if env_value:
        return env_value
    if not installed:
        print(missing_hint)
        sys.exit(1)
    if len(installed) == 1:
        return installed[0]
    print(f"Available {label}s:")
    for i, name in enumerate(installed, 1):
        marker = " (default)" if name == default else ""
        print(f"  {i}. {name}{marker}")
    while True:
        choice = input(f"Pick a {label} [1-{len(installed)}, blank for default]: ").strip()
        if not choice:
            return default if default in installed else installed[0]
        if choice.isdigit() and 1 <= int(choice) <= len(installed):
            return installed[int(choice) - 1]
        if choice in installed:
            return choice
        print("invalid; try again.")


def main() -> None:
    parser = argparse.ArgumentParser(prog="voice-chat", description="Local voice chatbot")
    parser.add_argument(
        "--model", "-m",
        help="Ollama model tag (default: $VOICE_CHAT_MODEL or interactive pick).",
    )
    parser.add_argument(
        "--voice", "-v",
        help="Piper voice name, without .onnx (default: $VOICE_CHAT_VOICE or interactive pick).",
    )
    args = parser.parse_args()

    model = _pick(
        "model", list_installed_models(), DEFAULT_MODEL, args.model, "VOICE_CHAT_MODEL",
        f"No ollama models installed. Pull one first, e.g. `ollama pull {DEFAULT_MODEL}`.",
    )
    voice = _pick(
        "voice", list_installed_voices(), DEFAULT_VOICE, args.voice, "VOICE_CHAT_VOICE",
        "No Piper voices in models/piper/. Drop a .onnx and matching .onnx.json file in there.",
    )
    print(f"Model: {model}   Voice: {voice}")
    print("Loading...", flush=True)
    llm = LLM(model=model)
    tts = TTS(voice=voice)
    print("Ready. Press SPACE to start talking, SPACE again to stop. Q to quit.", flush=True)

    fd = sys.stdin.fileno()
    old_settings = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        while True:
            ch = _read_key()
            if ch == " ":
                try:
                    _do_turn(llm, tts)
                except KeyboardInterrupt:
                    break
            elif ch in ("q", "\x03", "\x1b"):
                break
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
        tts.close()
        print("\nBye.")


if __name__ == "__main__":
    main()

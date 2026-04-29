# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Running the app

- `./run.sh [args]` — activates `.venv` and runs `python -m src.main`. The wrapper also filters out onnxruntime's GPU-discovery noise on stderr (those logs ignore `ORT_LOG_SEVERITY_LEVEL`, so the filter is a shell-level workaround — keep it in mind if a real error gets swallowed).
- `./run.sh --model <ollama-tag> --voice <piper-name>` — bypass the interactive picker. Equivalents: `VOICE_CHAT_MODEL`, `VOICE_CHAT_VOICE`.
- `./download_voice.sh <voice-name>` — fetches a Piper `.onnx` + `.onnx.json` pair from the rhasspy/piper-voices HuggingFace repo into `models/piper/`. Run with no args to see suggested voices. The script parses the voice name (`<lang>-<speaker>-<quality>`) to build the URL — non-standard names won't resolve.
- There is no test suite, linter, or build step configured. Dependencies install via `pip install -r requirements.txt` into the existing `.venv`.

## Audio device selection

Audio I/O goes through `pw-cat` (PipeWire). By default the app uses the system default source/sink (`wpctl set-default <id>`). Override per-process with:

- `VOICE_CHAT_INPUT=<pw-target>` — recording device
- `VOICE_CHAT_OUTPUT=<pw-target>` — playback device

When the wrong mic/speaker is being used, run the diagnostic scripts at the repo root — they bypass PipeWire and probe ALSA cards directly:

- `python diag_mic.py` — records 3s from every ALSA capture card via `plughw:N,0`, transcribes each, and tells you which card heard you.
- `python diag_speaker.py` — plays `/tmp/piper_test.wav` through every ALSA playback card so you can identify the speaker by ear.

Note: the diag scripts set `VOICE_CHAT_INPUT=plughw:N,0` (an ALSA name) and pass it to `pw-cat --target`, which works because PipeWire accepts ALSA device strings as targets. The intended end state is to pick a card and then `wpctl set-default` it, not to keep `plughw:` in the env.

## Architecture

The app is a single-process REPL that wires three local AI components together. The flow per turn is:

1. **`src/main.py`** — terminal UI. Puts stdin in cbreak mode and uses SPACE as a push-to-talk toggle (press to start, press again to stop). It owns the `LLM` and `TTS` instances across turns so model state persists.
2. **`src/audio.py`** — `record()` spawns `pw-cat --record` and reads raw 16 kHz mono int16 PCM until a `threading.Event` fires. `PCMSink` is the playback counterpart, holding an open `pw-cat --playback` stdin so TTS chunks can be streamed in without re-spawning per sentence.
3. **`src/stt.py`** — faster-whisper `tiny.en` on CPU (int8, 4 threads), lazily loaded on first call. `vad_filter=True` is what suppresses silence/noise turns.
4. **`src/llm.py`** — Ollama client. Holds a rolling message history capped at `MAX_TURNS = 12` (plus the system prompt). The system prompt explicitly tells the model its output is spoken, so it should avoid markdown/bullets/emoji — keep that intent if you change the prompt.
5. **`src/tts.py`** — Piper voice loaded from `models/piper/<voice>.onnx` (+ matching `.onnx.json`). The non-obvious bit: TTS runs as a background worker thread fed by a queue, and `feed()` accumulates LLM tokens and only enqueues sentences once `SENTENCE_RE` matches a complete sentence ≥ `MIN_FLUSH_LEN` chars. This is what makes the bot start speaking before the LLM finishes generating. `flush()` ships the trailing partial sentence; `wait_until_idle()` blocks the main thread until playback drains.

The streaming pipeline (LLM token → TTS sentence buffer → Piper synth → `PCMSink` → `pw-cat`) is the load-bearing design choice. Changes that break sentence segmentation, or that block the worker thread, will reintroduce the "wait for whole reply, then speak" latency the buffering exists to avoid.

## Conventions worth knowing

- `models/piper/` is the only voice-discovery path (`tts.list_installed_voices()` globs it). Voices need both the `.onnx` and `.onnx.json` to be picked up.
- Ollama model discovery uses whatever `ollama list` returns on the local daemon; `DEFAULT_MODEL = "gemma4:e2b"` is just the preferred default if it's installed.
- Picker precedence in `_pick()`: CLI flag → env var → interactive menu (auto-selects if only one option). If you add a new selectable resource, follow the same pattern.

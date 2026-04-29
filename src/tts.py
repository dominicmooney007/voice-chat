import queue
import re
import threading
from pathlib import Path

from piper import PiperVoice

from .audio import PCMSink

VOICES_DIR = Path(__file__).resolve().parent.parent / "models/piper"
DEFAULT_VOICE = "en_US-amy-medium"
SENTENCE_RE = re.compile(r"(.+?[.!?…][\"')\]]*)\s+", re.DOTALL)
MIN_FLUSH_LEN = 12

_STOP = object()


def list_installed_voices() -> list[str]:
    if not VOICES_DIR.is_dir():
        return []
    voices = []
    for onnx in VOICES_DIR.glob("*.onnx"):
        if onnx.with_suffix(".onnx.json").exists():
            voices.append(onnx.stem)
    return sorted(voices)


class TTS:
    def __init__(self, voice: str = DEFAULT_VOICE) -> None:
        path = VOICES_DIR / f"{voice}.onnx"
        if not path.exists():
            raise FileNotFoundError(f"voice not found: {path}")
        self.voice = PiperVoice.load(str(path))
        self.sink = PCMSink(sample_rate=self.voice.config.sample_rate, channels=1)
        self._q: queue.Queue = queue.Queue()
        self._buf = ""
        self._idle = threading.Event()
        self._idle.set()
        self._thread = threading.Thread(target=self._worker, daemon=True)
        self._thread.start()

    def feed(self, token: str) -> None:
        self._buf += token
        while True:
            m = SENTENCE_RE.match(self._buf)
            if not m or len(m.group(1)) < MIN_FLUSH_LEN:
                break
            sentence = m.group(1).strip()
            self._buf = self._buf[m.end():]
            if sentence:
                self._enqueue(sentence)

    def flush(self) -> None:
        tail = self._buf.strip()
        self._buf = ""
        if tail:
            self._enqueue(tail)

    def _enqueue(self, sentence: str) -> None:
        self._idle.clear()
        self._q.put(sentence)

    def wait_until_idle(self) -> None:
        self._q.join()
        self._idle.wait()

    def _worker(self) -> None:
        while True:
            item = self._q.get()
            try:
                if item is _STOP:
                    return
                for chunk in self.voice.synthesize(item):
                    self.sink.write(chunk.audio_int16_bytes)
            finally:
                self._q.task_done()
                if self._q.unfinished_tasks == 0:
                    self._idle.set()

    def close(self) -> None:
        self._q.put(_STOP)
        self._thread.join(timeout=2)
        self.sink.close()

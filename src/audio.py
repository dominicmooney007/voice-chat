import os
import subprocess
import threading

import numpy as np

INPUT_RATE = 16000


def _pw_target_args(env_var: str) -> list[str]:
    target = os.environ.get(env_var)
    return ["--target", target] if target else []


def record(stop_event: threading.Event) -> np.ndarray:
    """Record mono 16kHz int16 PCM via pw-cat until stop_event is set."""
    proc = subprocess.Popen(
        [
            "pw-cat", "--record", "--raw",
            "--rate", str(INPUT_RATE),
            "--channels", "1",
            "--format", "s16",
            *_pw_target_args("VOICE_CHAT_INPUT"),
            "-",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    chunks: list[bytes] = []

    def reader():
        while True:
            buf = proc.stdout.read(4096)
            if not buf:
                return
            chunks.append(buf)

    t = threading.Thread(target=reader, daemon=True)
    t.start()
    stop_event.wait()
    proc.terminate()
    try:
        proc.wait(timeout=1)
    except subprocess.TimeoutExpired:
        proc.kill()
    t.join(timeout=1)

    if not chunks:
        return np.zeros(0, dtype=np.int16)
    return np.frombuffer(b"".join(chunks), dtype=np.int16)


class PCMSink:
    def __init__(self, sample_rate: int, channels: int = 1):
        self.proc = subprocess.Popen(
            [
                "pw-cat", "--playback", "--raw",
                "--rate", str(sample_rate),
                "--channels", str(channels),
                "--format", "s16",
                *_pw_target_args("VOICE_CHAT_OUTPUT"),
                "-",
            ],
            stdin=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )

    def write(self, pcm: bytes) -> None:
        assert self.proc.stdin is not None
        try:
            self.proc.stdin.write(pcm)
            self.proc.stdin.flush()
        except BrokenPipeError:
            pass

    def close(self) -> None:
        if self.proc.stdin and not self.proc.stdin.closed:
            self.proc.stdin.close()
        try:
            self.proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self.proc.kill()

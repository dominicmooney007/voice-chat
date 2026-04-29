import numpy as np
from faster_whisper import WhisperModel

_model: WhisperModel | None = None


def _get_model() -> WhisperModel:
    global _model
    if _model is None:
        _model = WhisperModel(
            "tiny.en", device="cpu", compute_type="int8", cpu_threads=4
        )
    return _model


def transcribe(audio_int16: np.ndarray) -> str:
    if audio_int16.size < 1600:
        return ""
    audio = audio_int16.astype(np.float32) / 32768.0
    segments, _ = _get_model().transcribe(
        audio,
        language="en",
        beam_size=1,
        vad_filter=True,
        without_timestamps=True,
    )
    return " ".join(s.text.strip() for s in segments).strip()

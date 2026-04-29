"""Record 3s from every USB capture device, transcribe, and report which heard you."""
import os
import re
import subprocess
import sys
import threading
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from src import stt  # noqa: E402
from src.audio import record  # noqa: E402

out = subprocess.check_output(["arecord", "-l"], text=True)
cards = []
for line in out.splitlines():
    m = re.match(r"card (\d+):\s*([^\[,]+)\[([^\]]+)\]", line)
    if m:
        cards.append((m.group(1), m.group(3).strip()))

print(f"Capture cards: {cards}\n")

for card_idx, label in cards:
    device = f"plughw:{card_idx},0"
    os.environ["VOICE_CHAT_INPUT"] = device
    print(f"--- card {card_idx} ({label}) -> {device} ---")
    print("Speak NOW for 3 seconds...", flush=True)
    stop = threading.Event()
    threading.Timer(3.0, stop.set).start()
    audio = record(stop)
    amp = int(abs(audio).mean()) if audio.size else 0
    peak = int(abs(audio).max()) if audio.size else 0
    print(f"  samples={audio.size} ({audio.size/16000:.2f}s)  mean={amp}  peak={peak}")
    text = stt.transcribe(audio)
    print(f"  transcribed: {text!r}\n")
    time.sleep(0.5)

print("Pick the card whose transcript matches what you said, then run:")
print("  VOICE_CHAT_INPUT=plughw:N,0 ~/voice-chat/run.sh")

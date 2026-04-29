"""Play the same Piper test wav through each playback device to find your speaker."""
import re
import subprocess
import sys
import time

out = subprocess.check_output(["aplay", "-l"], text=True)
cards = []
for line in out.splitlines():
    m = re.match(r"card (\d+):\s*([^\[,]+)\[([^\]]+)\]", line)
    if m:
        cards.append((m.group(1), m.group(3).strip()))

print(f"Playback cards: {cards}\n")
print("Playing /tmp/piper_test.wav through each. Tell me which one you hear.\n")

for card_idx, label in cards:
    device = f"plughw:{card_idx},0"
    print(f"--- card {card_idx} ({label}) -> {device} ---", flush=True)
    r = subprocess.run(
        ["aplay", "-D", device, "/tmp/piper_test.wav"],
        capture_output=True, text=True,
    )
    if r.returncode != 0:
        print(f"  FAILED: {r.stderr.strip()}")
    else:
        print(f"  played ok")
    time.sleep(1)

print("\nAlso trying ALSA 'default' (whatever pipewire/system default is):")
r = subprocess.run(["aplay", "/tmp/piper_test.wav"], capture_output=True, text=True)
print(f"  rc={r.returncode}  {r.stderr.strip() or 'played ok'}")

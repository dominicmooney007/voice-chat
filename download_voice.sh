#!/usr/bin/env bash
# Download a Piper voice into ~/voice-chat/models/piper/.
# Usage:  ./download_voice.sh <voice-name>
#   e.g.  ./download_voice.sh en_US-ryan-medium
#         ./download_voice.sh en_GB-alan-medium
#         ./download_voice.sh en_US-lessac-medium
#
# Run with no args to see suggested voices.
set -euo pipefail

DIR="$(dirname "$0")/models/piper"
mkdir -p "$DIR"

if [[ $# -eq 0 ]]; then
  cat <<'EOF'
Pick a voice and re-run with its name. A few good ones:

  en_US-amy-medium                  female US (already have it)
  en_US-lessac-medium               female US, calm/clear
  en_US-ryan-medium                 male US
  en_US-hfc_male-medium             male US, neutral
  en_US-hfc_female-medium           female US, neutral
  en_US-kathleen-low                female US, fast/light
  en_GB-alan-medium                 male UK
  en_GB-southern_english_female-low female UK, fast/light
  en_GB-northern_english_male-medium male UK (Yorkshire)

Browse the full catalog (samples + metadata):
  https://rhasspy.github.io/piper-samples/

Voice names follow:  <lang>-<speaker>-<quality>
EOF
  exit 0
fi

VOICE="$1"
LANG="${VOICE%%-*}"          # en_US
REGION="${LANG%_*}"          # en
COUNTRY="${LANG#*_}"         # US
REST="${VOICE#*-}"           # amy-medium  (or southern_english_female-low)
SPEAKER="${REST%-*}"         # amy         (or southern_english_female)
QUALITY="${REST##*-}"        # medium

BASE="https://huggingface.co/rhasspy/piper-voices/resolve/main/${REGION}/${LANG}/${SPEAKER}/${QUALITY}"
ONNX="${VOICE}.onnx"
JSON="${VOICE}.onnx.json"

if [[ -f "$DIR/$ONNX" && -f "$DIR/$JSON" ]]; then
  echo "$VOICE already installed in $DIR — nothing to do."
  exit 0
fi

echo "Downloading $VOICE from $BASE ..."
wget --show-progress -q -O "$DIR/$ONNX" "$BASE/$ONNX"
wget --show-progress -q -O "$DIR/$JSON" "$BASE/$JSON"
echo "Installed: $DIR/$ONNX ($(du -h "$DIR/$ONNX" | cut -f1))"
echo "Now select it: ~/voice-chat/run.sh --voice $VOICE"

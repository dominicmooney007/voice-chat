#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
source .venv/bin/activate
# Leave VOICE_CHAT_INPUT/OUTPUT unset to use pipewire's default source/sink
# (set with `wpctl set-default <id>`). Override with a pipewire target name if needed.
# onnxruntime's GPU-discovery logs at startup don't honour ORT_LOG_SEVERITY_LEVEL,
# so filter them at the shell. Real errors still pass through.
exec python -m src.main "$@" 2> >(grep -v -E 'onnxruntime:Default.*device_discovery' >&2)

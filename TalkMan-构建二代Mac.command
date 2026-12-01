#!/bin/bash
# Build the separate V2 preview app on an Apple Silicon Mac.
set -e
cd -- "$(dirname -- "$0")"
export TALKMAN_V2=1
python3 "TalkMan-构建Mac.py" --test-dmg "$@"

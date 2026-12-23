#!/usr/bin/env bash
# Score -> dry stems. The drum plays through MEINL HAND DRUM 001 and the DaemonV12 engine, the band through the Signature
# Rack and Timbre Lab. usage: render.sh OUT_DIR   (bank WAVs installed; see the instrument's README)
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"; repo="$(cd "$here/../.." && pwd)"; out="$(mkdir -p "$1" && cd "$1" && pwd)"
only="${2:-hands low bass tine bar reed}"
python3 "$here/score.py" "$out/score"
cd "$repo"
pids=()
for p in $only; do
  if [ "$p" = hands ] || [ "$p" = low ]; then
    ( rm -rf "$out/$p"; node human-percussion-lab/meinl-hand-drum-001/perform.ts "$out/score/drums-$p.json" "$out/$p" > "$out/$p.log" 2>&1
      node bin/daemonv12.js render "$out/$p/project.json" --out-dir "$out/$p/render" --format wav --stems --json >> "$out/$p.log" 2>&1 ) & pids+=($!)
  else
    ( rm -rf "$out/$p"; node --import ./timbre-lab/register.ts studio-001/rack/cli.ts render "$out/score/rack/$p.json" "$out/$p" --no-mp3 > "$out/$p.log" 2>&1 ) & pids+=($!)
  fi
done
ok=0; for p in "${pids[@]}"; do wait "$p" || ok=1; done
[ $ok = 0 ] || { tail -n 5 "$out"/*.log; exit 1; }

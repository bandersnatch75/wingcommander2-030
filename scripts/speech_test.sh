#!/bin/bash
# The speech FLIGHT reads from the player's COMMUNIC.Snn (src/gamedat.i gd_speech) against Python's (make_fly.speakers, container.py) :
# FLIGHT -DSPEECH_SUM for mission SSM (data : SOURCE=x tools-py/make_missions.py), $3e0 the blocks here, $3e4 the sum of their bytes.
# Usage : scripts/speech_test.sh [SSM...] (default : 010 072) ; ALL=1 : every pilot here (-DSPEECH_ALL : the LZW blocks of 28, 29 too)
source "$(dirname "$0")/hatari-common.sh"
cd "$ROOT" || exit 1
for S in ${@:-010 072}; do
  C="$ROOT/build/campaign/speech_$S"
  echo "b VBL = 550 :once :quiet :file $C.ini" > "$C.cmd"
  printf 'm $3e0 8\n' > "$C.ini"
  got=$(OPTS="-DSPEECH_SUM=1 ${ALL:+-DSPEECH_ALL=1}" scripts/flight_one.sh $S 600 --parse "$C.cmd" 2>&1 | grep -i "^000003e0" | head -1)
  want=$(tools/venv/bin/python - "$S" <<'P'
import os, sys, struct
sys.path.insert(0, "tools-py"); sys.path.insert(0, "tools-py/wc")
import make_fly, start_state, flight as f
from container import blocks
start_state.use("x" + sys.argv[1])
m = f.Mem(start_state.state(), None)
n = s = 0
for p in sorted(range(make_fly.PILOTS) if os.environ.get("ALL") else make_fly.speakers(m)):
    path = make_fly.G / f"COMMUNIC.S{p:02d}"
    if 0 <= p < make_fly.PILOTS and path.exists():
        for b in blocks(path.read_bytes()):
            if b[3]:
                n, s = n + 1, s + sum(b[3])
print(f"{n:08x} {s:08x}")
P
)
  echo "$S : FLIGHT $got ; Python $want"
  rm -f "$C.cmd" "$C.ini"
done

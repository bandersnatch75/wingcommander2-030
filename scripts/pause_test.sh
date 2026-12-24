#!/bin/bash
# The flight's pause (fly.s fl_pause) : P pressed (CTRL=1 : Ctrl+P), captures shots/pause1-3.png during it (VBL 1100, 1300, 1500),
# then Space, shots/pause4.png after (1650) ; prints the pixels changed between them (0, 0, then some).
# Usage : scripts/pause_test.sh [PROG.PRG] (default FIGHT.PRG ; a TT : MACHINE=tt KEY_WAIT=12 scripts/pause_test.sh FIGHT8.PRG)
source "$(dirname "$0")/hatari-common.sh"
PRG="${1:-FIGHT.PRG}"; T="$(mktemp -d)"; F="$T/fifo"; O="$ROOT/shots"
make -C "$ROOT" -s || exit 1
rm -f "$O"/pause[1-4].png
for n in 1 2 3 4; do printf 'screenshot %s/pause%s.png\n' "$O" $n > "$T/$n.ini"; done
printf 'b VBL = 1100 :trace :once :file %s/1.ini\nb VBL = 1300 :trace :once :file %s/2.ini\nb VBL = 1500 :trace :once :file %s/3.ini\nb VBL = 1650 :trace :once :file %s/4.ini\n' "$T" "$T" "$T" "$T" > "$T/i.ini"
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy "$HATARI" "${HATARI_OPTS[@]}" --sound off --fast-forward on --cmd-fifo "$F" \
  --parse "$T/i.ini" --run-vbls 1670 --auto "C:\\$PRG" > "$T/log" 2>&1 &
PID=$!
for i in $(seq 1 50); do [ -p "$F" ] && break; sleep 0.1; done
ev() { perl -e 'alarm 2; open(my $f, ">", $ARGV[0]) or exit 1; print $f "hatari-event $ARGV[1]\n"' "$F" "$1"; }
sleep ${KEY_WAIT:-3.5}
[ -n "$CTRL" ] && { ev "keydown 29"; sleep 0.2; }
ev "keydown 25"; sleep 0.3; ev "keyup 25"
[ -n "$CTRL" ] && ev "keyup 29"
# wait until the third capture, then Space
while [ ! -f $O/pause3.png ] && kill -0 $PID 2>/dev/null; do sleep 0.1; done
ev "keydown 57"; sleep 0.2; ev "keyup 57"
wait $PID; rm -rf "$T"
"$ROOT/tools/venv/bin/python" - "$O" <<'PY'
import sys, numpy as np
from PIL import Image
o = sys.argv[1]
im = [np.array(Image.open(f"{o}/pause{n}.png").convert("RGB")).astype(int) for n in (1, 2, 3, 4)]
print("pixels changed :", ", ".join(str(int((np.abs(im[i] - im[i + 1]).max(axis=2) > 0).sum())) for i in range(3)))
PY

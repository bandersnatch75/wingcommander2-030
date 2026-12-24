#!/bin/bash
# Test of the scenes on the 68030 (src/scene*.i) against the original : test_scene68.py takes the cases while WC2.EXE plays
# script N (the memory before each call of a ported function, the calls it makes : replayed) ; SCENET.PRG runs them in
# Hatari ; its writes are compared byte for byte. Usage : scripts/scene68_test.sh [N [LIMIT]] ; TICKS : how long the
# original plays (default 2400) ; VBL : Hatari's maximum (default 6000) ; KEEP=1 : files kept ; REUSE=1 : the last cases
# again (a control : a bug put in the source) ; SHOW : cases shown ; TRANS=1 : the ten transitions (the model's cases).
source "$(dirname "$0")/hatari-common.sh"
cd "$ROOT" || exit 1
if [ -n "$REUSE" ]; then tools/venv/bin/python tools-py/wc/test_scene68.py again || exit 1
elif [ -n "$TRANS" ]; then tools/venv/bin/python tools-py/wc/test_scene68.py trans || exit 1
else tools/venv/bin/python tools-py/wc/test_scene68.py case "${1:-100}" "${2:-40}" || exit 1; fi
rm -f build/tests/SCENET.PRG emu/hd/SCENET.OUT
make -s build/tests/SCENET.PRG || exit 1
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy "$HATARI" "${HATARI_OPTS[@]}" \
  --sound off --fast-forward on --run-vbls "${VBL:-6000}" --auto "C:\\SCENET.PRG" >/dev/null 2>&1 &
PID=$!
LAST=0; STILL=0
while kill -0 $PID 2>/dev/null; do                      # (the last case written : this Hatari stopped, not its VBLs waited for)
  tools/venv/bin/python tools-py/wc/test_scene68.py done && { kill $PID; break; }
  NOW=$(stat -f %z emu/hd/SCENET.OUT 2>/dev/null || echo 0)
  if [ "$NOW" = "$LAST" ]; then STILL=$((STILL + 1)); else STILL=0; LAST=$NOW; fi
  [ $STILL -ge 60 ] && { echo "SCENET.PRG : nothing written for 2 min, stopped"; kill $PID; break; }
  sleep 2
done
wait $PID 2>/dev/null
tools/venv/bin/python tools-py/wc/test_scene68.py compare
R=$?
[ -n "$KEEP" ] || rm -rf emu/hd/SCENET.IN emu/hd/SCENET.OUT emu/hd/GDTEST
exit $R

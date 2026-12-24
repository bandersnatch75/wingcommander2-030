#!/bin/bash
# The OPL2's synthesis on the DSP (src/opl.a56) against the model opl2.Light, to the bit, and its load, in Hatari.
# Usage : scripts/opl_test.sh [FIRST [LAST [WRITES.pkl]]] ; default build/data/opl_writes.pkl (the introduction : opl2.py
# capture 1800 build/data/opl_writes.pkl) ; VBL : maximum duration (ticks 49-1800 : VBL=60000, ~5 min).
source "$(dirname "$0")/hatari-common.sh"
cd "$ROOT" || exit 1
A="${1:-49}"; B="${2:-400}"; W="${3:-build/data/opl_writes.pkl}"
[ -f "$W" ] || tools/venv/bin/python tools-py/wc/opl2.py capture 1800 "$W" || exit 1
tools/venv/bin/python tools-py/wc/test_opl.py case "$W" "$A" "$B" || exit 1
rm -f build/tests/OPLT.PRG emu/hd/OPLT.BIN
make -s build/tests/OPLT.PRG || exit 1
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy "$HATARI" "${HATARI_OPTS[@]}" \
  --sound off --fast-forward on --run-vbls "${VBL:-20000}" --auto "C:\\OPLT.PRG" >/dev/null 2>&1
tools/venv/bin/python tools-py/wc/test_opl.py compare "$W" "$A" "$B"

#!/bin/bash
# The TT's OPL2 on the 68030 (src/opl68.i) against the model opl2.Tt, to the bit, and its load, in Hatari (a TT, 32 MHz).
# Usage : scripts/opl68_test.sh [FIRST [LAST [WRITES.pkl]]] ; default build/data/opl_writes.pkl (the introduction's music :
# opl2.py capture 1800 build/data/opl_writes.pkl) ; MACHINE=falcon : on the Falcon instead.
MACHINE="${MACHINE:-tt}"
source "$(dirname "$0")/hatari-common.sh"
cd "$ROOT" || exit 1
A="${1:-49}"; B="${2:-400}"; W="${3:-build/data/opl_writes.pkl}"
[ -f "$W" ] || tools/venv/bin/python tools-py/wc/opl2.py capture 1800 "$W" || exit 1
tools/venv/bin/python tools-py/wc/test_opl68.py case "$W" "$A" "$B" || exit 1
rm -f build/tests/OPLT68.PRG emu/hd/OPLT68.BIN
make -s build/tests/OPLT68.PRG || exit 1
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy "$HATARI" "${HATARI_OPTS[@]}" \
  --sound off --fast-forward on --run-vbls "${VBL:-20000}" --auto "C:\\OPLT68.PRG" >/dev/null 2>&1
tools/venv/bin/python tools-py/wc/test_opl68.py compare "$W" "$A" "$B"

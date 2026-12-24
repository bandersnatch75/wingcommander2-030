#!/bin/bash
# Test of src/scale.i (68030) against tools-py/wc/scale.py : ECHT.PRG (or ECHT16.PRG with
# BPP=2) draws the cases of build/data/echt.bin in Hatari and writes C:\ECHT.BIN, then compared
# case by case with the model. Usage : scripts/scale_test.sh [N [SEED]] (new cases : N drawn) ;
# BPP=2 : 16-bit output (enlargement included) ; S="SMIN SMAX" : range of scales of the drawn cases
# (8.8, e.g. S="256 1024" : enlargement) ; VBL : maximum duration (default 6000).
source "$(dirname "$0")/hatari-common.sh"
cd "$ROOT" || exit 1
if [ -n "$1" ]; then
  tools/venv/bin/python tools-py/wc/test_scale.py case "$1" "${2:-1}" ${S:-} || exit 1
  # (make compares the dates to the second : without this, an ECHT.PRG made in the same second
  #  would keep the old cases)
  rm -f build/tests/ECHT.PRG build/tests/ECHT16.PRG build/tests/ECHB.PRG
fi
PRG=ECHT; [ "${BPP:-1}" = 2 ] && PRG=ECHT16
make -s "build/tests/$PRG.PRG" || exit 1
rm -f emu/hd/ECHT.BIN
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy "$HATARI" "${HATARI_OPTS[@]}" \
  --sound off --fast-forward on --run-vbls "${VBL:-6000}" --auto "C:\\$PRG.PRG" >/dev/null 2>&1
tools/venv/bin/python tools-py/wc/test_scale.py compare "${BPP:-1}"

#!/bin/bash
# Test of src/flight.i and src/controls.i (68030) against the Python model (tools-py/wc/flight.py, itself checked against
# WC2.EXE by test_flight.py) : VOLT.PRG computes the cases of build/data/volt.bin in Hatari and writes C:\VOLT.BIN,
# compared with the model. Usage : scripts/flight68_test.sh [N [SEED]] (N cases per operation) ; PRG=VOLTS : the paths of
# the 68060 ; VBL : maximum duration (default 3000).
source "$(dirname "$0")/hatari-common.sh"
cd "$ROOT" || exit 1
PRG="${PRG:-VOLT}"
tools/venv/bin/python tools-py/wc/test_flight68.py case "${1:-400}" "${2:-1}" || exit 1
rm -f "build/tests/$PRG.PRG" emu/hd/VOLT.BIN
make -s "build/tests/$PRG.PRG" || exit 1
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy "$HATARI" "${HATARI_OPTS[@]}" \
  --sound off --fast-forward on --run-vbls "${VBL:-3000}" --auto "C:\\$PRG.PRG" >/dev/null 2>&1
tools/venv/bin/python tools-py/wc/test_flight68.py compare

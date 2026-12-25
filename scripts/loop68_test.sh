#!/bin/bash
# Test of src/loop.i (68030) against the Python model (tools-py/wc/loop.py, itself checked against WC2.EXE by test_loop.py) :
# LOOPT.PRG runs the cases of C:\LOOPT.IN in Hatari, then a flight from the start of the first mission with random keys ; the
# whole state after each is compared. Usage : scripts/loop68_test.sh [N [STEPS [SEED]]] ; PRG=LOOPTS : the paths of the
# 68060 ; VBL : maximum duration (default 3000) ; KEEP=1 : files kept ;
# ONLY=text : the functions whose name contains it (ONLY=ai : those of the AI) ;
# FROM=fight : the flight starts at the first fight of the campaign ; FROM=lock : at a fight in a ship with guided missiles.
# CAMPAIGN=1 : Special Operations 1's rules (flight.CAMPAIGN in the model, w_campaign in LOOPT : -DFL_CAMPAIGN=1).
source "$(dirname "$0")/hatari-common.sh"
cd "$ROOT" || exit 1
PRG="${PRG:-LOOPT}"
tools/venv/bin/python tools-py/wc/test_loop68.py case "${1:-30}" "${2:-200}" "${3:-1}" || exit 1
rm -f "build/tests/$PRG.PRG" emu/hd/LOOPT.OUT
if [ -n "$CAMPAIGN" ]; then             # (CAMPAIGN=1 : Special Operations 1's rules, in the model and in LOOPT : -DFL_CAMPAIGN)
  O="-DFL_CAMPAIGN=$CAMPAIGN"; [ "$PRG" = LOOPTS ] && O="$O -DSLOW=1"
  make -s OPTS="$O" "build/tests/$PRG.PRG" || exit 1
else
  make -s "build/tests/$PRG.PRG" || exit 1
fi
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy "$HATARI" "${HATARI_OPTS[@]}" \
  --sound off --fast-forward on --run-vbls "${VBL:-3000}" --auto "C:\\$PRG.PRG" >/dev/null 2>&1
tools/venv/bin/python tools-py/wc/test_loop68.py compare
R=$?
[ -n "$KEEP" ] || rm -f emu/hd/LOOPT.IN emu/hd/LOOPT.OUT
exit $R

#!/bin/bash
# Pixels of the flight's display (src/fly.s) against the original's screen : states of WC2.EXE run in the bench, drawn by
# RENDT.PRG in Hatari (tools-py/wc/test_render.py). Usage : scripts/render_test.sh [STEPS [EVERY [SEED [DAMAGE]]]] ; VBL : maximum.
[ -n "$RENDT8" ] && export MACHINE=${MACHINE:-tt}   # (the 8-bit programs refuse a Falcon)
source "$(dirname "$0")/hatari-common.sh"
cd "$ROOT" || exit 1
tools/venv/bin/python tools-py/wc/test_render.py case "${1:-300}" "${2:-5}" "${3:-1}" "${4:-0}" | tail -1 || exit 1
# STATE=lock : in a fight with guided missiles (RENDTL.PRG)
PRG=RENDT
[ "$STATE" = lock ] && PRG=RENDTL
[ "$STATE" = jump ] && PRG=RENDTJ
[ -n "$RENDT8" ] && PRG=${PRG}8      # (RENDT8=1 : the TT's 8-bit flight, run on a Falcon : its pixels before tt8.i)   # (the player in a Broadsword, J : the view from outside)
rm -f emu/hd/RENDT.OUT
make -s build/tests/$PRG.PRG || exit 1
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy "$HATARI" "${HATARI_OPTS[@]}" \
  --sound off --fast-forward on --run-vbls "${VBL:-3000}" --auto "C:\\$PRG.PRG" >/dev/null 2>&1
tools/venv/bin/python tools-py/wc/test_render.py compare
R=$?
[ -n "$KEEP" ] || rm -f emu/hd/RENDT.IN emu/hd/RENDT.OUT
exit $R

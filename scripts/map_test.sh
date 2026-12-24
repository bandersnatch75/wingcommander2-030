#!/bin/bash
# The navigation map of the flight (src/navmap.i) against its model (tools-py/wc/navmap.py, 0 pixel against the original) : the steps
# recorded by `navmap.py trace` drawn by MAPT.PRG in Hatari (~20 s). KEEP=1 : its files kept ; VBL : maximum.
source "$(dirname "$0")/hatari-common.sh"
cd "$ROOT" || exit 1
tools/venv/bin/python tools-py/wc/navmap.py mapt in || exit 1
make -s build/tests/MAPT.PRG || exit 1
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy "$HATARI" "${HATARI_OPTS[@]}" \
  --sound off --fast-forward on --run-vbls "${VBL:-3000}" --auto "C:\\MAPT.PRG" >/dev/null 2>&1
tools/venv/bin/python tools-py/wc/navmap.py mapt compare

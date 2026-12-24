#!/bin/bash
# The OPL2 and the sampler on one DSP (src/osam.a56) against their model, in Hatari : OSAMT.PRG's 60 ticks (4 OPL2 channels,
# two off at tick 20, one on again at 40, 4 voices), the frames the DSP sent back -> tools-py/wc/test_osam.py. ~20 s.
source "$(dirname "$0")/hatari-common.sh"
cd "$ROOT" || exit 1
rm -f build/tests/OSAMT.PRG emu/hd/OSAMT.BIN
make -s build/tests/OSAMT.PRG || exit 1
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy "$HATARI" "${HATARI_OPTS[@]}" \
  --sound off --fast-forward on --run-vbls "${VBL:-3000}" --auto "C:\\OSAMT.PRG" >/dev/null 2>&1
[ -f emu/hd/OSAMT.BIN ] || { echo "no OSAMT.BIN" >&2; exit 1; }
tools/venv/bin/python tools-py/wc/test_osam.py

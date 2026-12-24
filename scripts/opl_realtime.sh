#!/bin/bash
# The AdLib played at the real DSP's speed, in Hatari (tools-py/wc/opl_realtime.py) : the ring's underruns and margin.
# Usage : scripts/opl_realtime.sh [VBL [LOAD [RING_WORDS]]]   (default 2000 1 128 ; ~1 min per 1000 VBLs)
# src/opl.a56 is swapped for the variant during the build, then given back. Expected : X:$79 0 ; X:$7A well under 127.
source "$(dirname "$0")/hatari-common.sh"
cd "$ROOT" || exit 1
VBL="${1:-2000}"; LOAD="${2:-1}"; RING="${3:-128}"
D="$(mktemp -d)"
cp src/opl.a56 "$D/opl.a56"
restore() {
  cp "$D/opl.a56" src/opl.a56; sleep 1; touch src/opl.a56
  rm -f build/tests/FIGHT.PRG emu/hd/FIGHT.PRG; rm -rf "$D"
}
trap restore EXIT
tools/venv/bin/python tools-py/wc/opl_realtime.py "$D/opl.a56" src/opl.a56 "$LOAD" "$RING" || exit 1
sleep 1; rm -f build/tests/FIGHT.PRG
make -s build/data/opl.dsp build/data/opl68tab.i build/tests/FIGHT.PRG >/dev/null 2>&1 || { echo "make failed"; exit 1; }
printf 'dm x:$79-$7b\n' > "$D/d.ini"
printf "b VBL = %s :trace :once :file %s\n" "$VBL" "$D/d.ini" > "$D/i.ini"
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy "$HATARI" "${HATARI_OPTS[@]}" --sound 49170 --sound-sync on --fast-forward off \
  --parse "$D/i.ini" --run-vbls $((VBL + 2)) --auto "C:\\FIGHT.PRG" > "$D/log.txt" 2>&1
grep -E '^X ram:00(79|7a|7b)' "$D/log.txt"

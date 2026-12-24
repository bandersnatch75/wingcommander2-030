#!/bin/bash
# FLIGHT.PRG for one mission of the campaign, alone (its data : build/campaign/hd/DATA, its start made by the 68030 with the bench's gameflow and seed : build/data/camp_inputs.i), without a window : a picture
# shots/flight_SSM.png after VBL vertical blanks ; the rest of the arguments go to Hatari (e.g. --trace gemdos). OPTS : options of the
# assembler. Usage : scripts/flight_one.sh SSM [VBL] [hatari options...] ; WINDOW=1 : in a window with the sound, to fly it (VBL ignored).
source "$(dirname "$0")/hatari-common.sh"
[ -s "$ROOT/build/campaign/hd/DATA/MUSIC.DAT" ] || "$ROOT/tools/venv/bin/python" "$ROOT/tools-py/wc/make_music.py" "$ROOT/build/campaign/hd/DATA/MUSIC.DAT" > /dev/null  # (CAMP's installer makes it)
S=$1; V=${2:-900}; shift; [ $# -gt 0 ] && shift
"$ROOT/tools/bin/vasmm68k_mot" -m68030 -Ftos -tos-flags=7 -quiet -DCAMP_CHILD=1 -DCAMP_MISSION=$((10#${S:0:2} * 256 + ${S:2:1})) $OPTS -I "$ROOT/src" \
  -I "$ROOT/build/data" -o "$ROOT/build/campaign/hd/F$S.PRG" "$ROOT/src/fly.s" || exit 1
if [ -n "$WINDOW" ]; then
  "$HATARI" ${HATARI_OPTS[*]/$ROOT\/emu\/hd/$ROOT/build/campaign/hd} --zoom 2 --sound-sync on --sound-buffer-size 20 "$@" --auto "C:\\F$S.PRG"
  rm -f "$ROOT/build/campaign/hd/F$S.PRG"; exit
fi
C="$ROOT/build/campaign/flight_$S"; printf 'screenshot %s\n' "$ROOT/shots/flight_$S.png" > "$C.ini"
echo "b VBL = $V :once :quiet :trace :file $C.ini" > "$C.cmd"
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy "$HATARI" ${HATARI_OPTS[*]/$ROOT\/emu\/hd/$ROOT/build/campaign/hd} --sound off --fast-forward on \
  --conout 2 --parse "$C.cmd" --run-vbls $((V + 3)) "$@" --auto "C:\\F$S.PRG"
rm -f "$ROOT/build/campaign/hd/F$S.PRG" "$C.ini" "$C.cmd"

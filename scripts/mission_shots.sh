#!/bin/bash
# The missions of the campaign (build/campaign/hd/DATA : FLIGHT.DAT, CPITnn.DAT, tools-py/make_missions.py ; the start made by the 68030 ; FLIGHT.PRG assembled for each with -DCAMP_MISSION) run alone, without a window, six at a time : a picture of each
# after VBL (default 900) vertical blanks -> shots/missions.png (in the order of the names), and those that crashed. Usage :
# [VBL=900] scripts/mission_shots.sh [SSM...] (default : all).
source "$(dirname "$0")/hatari-common.sh"
[ -s "$ROOT/build/campaign/hd/DATA/MUSIC.DAT" ] || "$ROOT/tools/venv/bin/python" "$ROOT/tools-py/wc/make_music.py" "$ROOT/build/campaign/hd/DATA/MUSIC.DAT" > /dev/null  # (CAMP's installer makes it)
D="$ROOT/build/campaign/shots"; mkdir -p "$D" "$ROOT/shots"; rm -f "$D"/*.png "$D"/*.log
export ROOT HATARI D VBL="${VBL:-900}" OPTIONS="${HATARI_OPTS[*]/$ROOT\/emu\/hd/$ROOT/build/campaign/hd}"
one() {
  "$ROOT/tools/bin/vasmm68k_mot" -m68030 -Ftos -tos-flags=7 -quiet -DCAMP_CHILD=1 -DCAMP_MISSION=$((10#${1:0:2} * 256 + ${1:2:1})) -I "$ROOT/src" -I "$ROOT/build/data" \
    -o "$ROOT/build/campaign/hd/F$1.PRG" "$ROOT/src/fly.s" || return
  printf 'screenshot %s\n' "$D/$1.png" > "$D/$1.ini"; echo "b VBL = $VBL :once :quiet :trace :file $D/$1.ini" > "$D/$1.cmd"
  SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy "$HATARI" $OPTIONS --sound off --fast-forward on --conout 2 --parse "$D/$1.cmd" \
    --run-vbls $((VBL+3)) --auto "C:\\F$1.PRG" > "$D/$1.log" 2>&1
  rm -f "$ROOT/build/campaign/hd/F$1.PRG"
}
export -f one
if [ $# = 0 ]; then set -- $(cd "$ROOT/build/campaign/data" && ls -d [0-9][0-9][0-9]); fi
echo "$@" | tr ' ' '\n' | xargs -P 6 -I{} bash -c 'one {}'
grep -l "Panic\|Bus Error\|Address Error" "$D"/*.log
"$ROOT/tools/venv/bin/python" - "$D" "$ROOT/shots/missions.png" <<'P'
import sys
from pathlib import Path
from PIL import Image
f = sorted(Path(sys.argv[1]).glob("*.png"))
n = 8 if len(f) > 9 else 3
s = Image.new("RGB", (n * 324, (len(f) + n - 1) // n * 204))
for i, p in enumerate(f):
    s.paste(Image.open(p).convert("RGB").resize((320, 200)), (i % n * 324, i // n * 204))
s.save(sys.argv[2])
print(len(f), "pictures")
P

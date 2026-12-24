#!/bin/bash
# Which parts of SCENE.IN the scenes read (the installer's question : docs/decisions.md) : SCENE.PRG run on a given memory file (IN, as
# make_scene.py's) on its own drive build/scene/probe/NAME, captures and $3e0 at the VBLs of SHOT ; prints a hash per capture.
# Usage : SHOT="600 1200 ..." scripts/scene_probe.sh IN NAME. Data of the copy : never distributed.
cd "$(dirname "$0")/.." || exit 1
IN="$1"; NAME="$2"; D="$PWD/build/scene/probe"; HDN="$D/$NAME"
mkdir -p "$HDN" || exit 1
[ -e "$HDN/GAMEDAT" ] || cp -Rc orig/gog/GAMEDAT "$HDN/GAMEDAT" || exit 1
make -s build/data/music.bin build/data/opl_tab.bin build/data/opl.dsp build/data/opl68tab.i build/data/loader.boot || exit 1
[ -s "$D/SCENE.PRG" ] || tools/bin/vasmm68k_mot -m68030 -Ftos -quiet -DTRACE=1 $OPTS -I src -I build/data -o "$D/SCENE.PRG" src/play.s || exit 1
cp "$D/SCENE.PRG" "$HDN/SCENE.PRG"; mkdir -p "$HDN/DATA"; cp "$IN" "$HDN/DATA/SCENE.IN"; cp "$IN" "$HDN/DATA/SCENE.INR"
HD="$HDN" source scripts/hatari-common.sh
CMD="$HDN/shots.ini"; : > "$CMD"; LAST=0
for V in ${SHOT:-600 1200 1800 2400 3000 3600}; do
  printf 'screenshot %s\nm $3e0-$3fc\n' "$HDN/s$V.png" > "$HDN/s$V.ini"
  echo "b VBL = $V :once :quiet :trace :file $HDN/s$V.ini" >> "$CMD"; LAST=$V
done
env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy "$HATARI" "${HATARI_OPTS[@]}" --sound off --fast-forward on --conout 2 \
  --parse "$CMD" --run-vbls $((LAST+5)) --auto 'C:\SCENE.PRG' > "$HDN/log.txt" 2>&1
for V in ${SHOT:-600 1200 1800 2400 3000 3600}; do
  printf '%s %s\n' "$V" "$(md5 -q "$HDN/s$V.png" 2>/dev/null)"
done
grep -a "^000003" "$HDN/log.txt" | md5 | sed "s/^/traces /"

#!/bin/bash
# A whole scene of the game on the Falcon (src/play.s, SCENE.PRG), in a Hatari window. Usage : scripts/scene.sh [N] : an incident of the
# campaign (2, 100, 105... ; default -1 : the introduction of a new game). SHOT="VBL..." : captures without a window instead
# (shots/scene_N_VBL.png). Its own drive (build/scene : files of the player's copy, never distributed). In a window : the sound chosen at
# the start (1 the AdLib, 2 a Roland MT-32 on the MIDI port : Hatari's MIDI out, MIDI=1). CARD=1 : the MT-32 without the choice.
cd "$(dirname "$0")/.." || exit 1
N="${1:--1}"; D="$PWD/build/scene"; N="$N${CAMPAIGN:+c$CAMPAIGN}"; HDN="$D/hd$N"
mkdir -p "$HDN" "$D/in" shots || exit 1
[ -e "$HDN/GAMEDAT" ] || cp -Rc orig/gog/GAMEDAT "$HDN/GAMEDAT" || exit 1
make -s build/data/music.bin build/data/opl_tab.bin build/data/opl.dsp build/data/opl68tab.i build/data/loader.boot || exit 1
MENU=-DSND_MENU; [ -n "$SHOT" ] && MENU=; [ -n "$CARD" ] && MENU="-DSND_CARD=$CARD"
tools/bin/vasmm68k_mot -m68030 -Ftos -tos-flags=7 -quiet ${SHOT:+-DTRACE=1} $MENU $OPTS -I src -I build/data -o "$HDN/SCENE.PRG" src/play.s || exit 1
[ -s "$D/in/$N" ] || { echo "Preparing scene $N (once)..."; tools/venv/bin/python tools-py/wc/make_scene.py "${N%c*}" "$D/in/$N" > "$D/make$N.txt" 2>&1; } || { tail -3 "$D/make$N.txt"; exit 1; }
[ -s "$D/in/$N.r" ] || { echo "Preparing scene $N with a Roland (once)..."; BENCH_CFG="v r904 c25 d1" tools/venv/bin/python tools-py/wc/make_scene.py "${N%c*}" "$D/in/$N.r" > "$D/make$N.r.txt" 2>&1; } || { tail -3 "$D/make$N.r.txt"; exit 1; }
mkdir -p "$HDN/DATA"
cp "$D/in/$N" "$HDN/DATA/SCENE.IN"
cp "$D/in/$N.r" "$HDN/DATA/SCENE.INR"
HD="$HDN" source scripts/hatari-common.sh
if [ -n "$SHOT" ]; then
  CMD="$D/shots$N.ini"; : > "$CMD"; LAST=0
  for V in $SHOT; do
    printf 'screenshot %s\nm $3e0-$3fc\n' "$PWD/shots/scene_${N}_$V.png" > "$D/s${N}_$V.ini"
    echo "b VBL = $V :once :quiet :trace :file $D/s${N}_$V.ini" >> "$CMD"; LAST=$V
  done
  exec env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy "$HATARI" "${HATARI_OPTS[@]}" --sound "${SOUND:-off}" --fast-forward on --conout 2 \
    --parse "$CMD" --run-vbls $((LAST+5)) --auto 'C:\SCENE.PRG' > "$D/log_$N.txt" 2>&1
fi
[ -n "$MIDI" ] && HATARI_OPTS+=(--midi on)
exec "$HATARI" "${HATARI_OPTS[@]}" --zoom 2 --sound-sync on --sound-buffer-size 20 --auto 'C:\SCENE.PRG'

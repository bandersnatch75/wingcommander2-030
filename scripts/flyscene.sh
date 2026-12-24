#!/bin/bash
# A mission's script played inside the flight (src/flyscene.i : FSCENE.PRG run by the flight, src/play.s -DFLIGHT_CHILD), in a Hatari
# window. Usage : scripts/flyscene.sh [N [PROG]] : the script N (default 100) asked at the 40th step of PROG (FIGHT, default ; FLY, LOCK) ;
# N = 0 : none asked (the mission's own events only). CARD=1 : the MT-32 (its timbres not sent : a real MT-32 keeps them from an earlier
# run) ; MIDI=1 : Hatari's MIDI out ; EVENT=n (with N = 0, PROG FLY) : a real event (1 n 0) put in sector ESECTOR (default 1), the autopilot
# asked at step 40 : the scene by the mission's own paths ; SHOT="VBL..." : captures shots/flyscene_N_VBL.png without a window. Its own drive (build/flyscene :
# files of the player's copy, never distributed).
cd "$(dirname "$0")/.." || exit 1
N="${1:-100}"; P="${2:-FIGHT}"; D="$PWD/build/flyscene"; HDN="$D/hd"
mkdir -p "$HDN" build/scene/in shots || exit 1
[ -e "$HDN/GAMEDAT" ] || cp -Rc orig/gog/GAMEDAT "$HDN/GAMEDAT" || exit 1
make -s build/data/music.bin build/data/opl_tab.bin build/data/opl.dsp build/data/opl68tab.i build/data/loader.boot build/tests/$P.PRG > /dev/null || exit 1
IN=build/scene/in
[ -s "$IN/100" ] || { echo "Preparing the flight's scene memory (once)..."; tools/venv/bin/python tools-py/wc/make_scene.py 100 "$IN/100" > "$D/make.txt" 2>&1; } || exit 1
[ -s "$IN/100.r" ] || { echo "Preparing it with a Roland (once)..."; BENCH_CFG="v r904 c25 d1" tools/venv/bin/python tools-py/wc/make_scene.py 100 "$IN/100.r" > "$D/make.r.txt" 2>&1; } || exit 1
mkdir -p "$HDN/DATA"; cp "$IN/100" "$HDN/DATA/FLYSCENE.IN"; cp "$IN/100.r" "$HDN/DATA/FLYSCENE.INR"
tools/bin/vasmm68k_mot -m68030 -Ftos -tos-flags=7 -quiet -DFLIGHT_CHILD ${SHOT:+-DTRACE=1} -I src -I build/data -o "$HDN/FSCENE.PRG" src/play.s || exit 1
case "$P" in FIGHT) O="-DFIGHT=1";; LOCK) O="-DLOCKF=1";; *) O="";; esac
[ "$N" != 0 ] && O="$O -DSCENE_TEST=$N"
[ -n "$CARD" ] && O="$O -DSND_CARD=$CARD"
[ -n "$EVENT" ] && O="$O -DEVENT_TEST=$EVENT -DAUTO_DEMO=1 ${ESECTOR:+-DEVENT_SECTOR=$ESECTOR}"
tools/bin/vasmm68k_mot -m68030 -Ftos -tos-flags=7 -quiet $O $OPTS -I src -I build/data -o "$HDN/$P.PRG" src/fly.s || exit 1
HD="$HDN" source scripts/hatari-common.sh
if [ -n "$SHOT" ]; then
  CMD="$D/shots.ini"; : > "$CMD"; LAST=0
  for V in $SHOT; do
    printf 'screenshot %s\nm $3e0-$400\n' "$PWD/shots/flyscene_${N}_$V.png" > "$D/s_$V.ini"
    echo "b VBL = $V :once :quiet :trace :file $D/s_$V.ini" >> "$CMD"; LAST=$V
  done
  exec env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy "$HATARI" "${HATARI_OPTS[@]}" --sound "${SOUND:-off}" --fast-forward on --conout 2 \
    --parse "$CMD" --run-vbls $((LAST+5)) --auto "C:\\$P.PRG" > "$D/log.txt" 2>&1
fi
[ -n "$MIDI" ] && HATARI_OPTS+=(--midi on)
exec "$HATARI" "${HATARI_OPTS[@]}" --zoom 2 --sound-sync on --sound-buffer-size 20 --auto "C:\\$P.PRG"

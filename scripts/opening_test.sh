#!/bin/bash
# The opening (src/opening.i, OPENT.PRG = play.s -DCAMPAIGN -DOPEN_TEST) against the original's : each picture's crc32 (the window and the
# DAC), the music's position as the original's at each key check (tools-py/wc/opening.py ; its trace : once, ~10 s). Own drive build/opening/hd
# (files of the player's copy : never distributed). VBL : Hatari's limit (default 30000, fast forward).
cd "$(dirname "$0")/.." || exit 1
HDN="$PWD/build/opening/hd"; mkdir -p "$HDN" || exit 1
[ -e "$HDN/GAMEDAT" ] || cp -Rc orig/gog/GAMEDAT "$HDN/GAMEDAT" || exit 1
PY=tools/venv/bin/python
[ -s build/data/opening.pkl ] || $PY tools-py/wc/opening.py trace || exit 1
$PY tools-py/wc/opening.py input "$HDN/OPENT.IN" || exit 1
[ -s build/scene/in/-1 ] || { echo "build/scene/in/-1 missing : run scripts/campaign.sh once"; exit 1; }
mkdir -p "$HDN/DATA"; cp build/scene/in/-1 "$HDN/DATA/SCENE.IN"
$PY tools-py/wc/make_cmtext.py > /dev/null; $PY tools-py/wc/make_cmtext.py dat "$HDN/DATA/TEXTS.DAT"
[ -s "$HDN/DATA/MUSIC.DAT" ] || $PY tools-py/wc/make_music.py "$HDN/DATA/MUSIC.DAT" > /dev/null || exit 1
tools/bin/vasmm68k_mot -m68030 -Ftos -quiet -DCAMPAIGN=1 -DSND_CARD=2 -DOPEN_TEST=1 $OPTS -I src -I build/data -L "$HDN.lst" -o "$HDN/OPENT.PRG" src/play.s || exit 1
rm -f "$HDN/OPENT.OUT"
HD="$HDN" source scripts/hatari-common.sh
if [ -n "$LOOK" ]; then                               # LOOK=vbl : a picture and \$3c0-\$3ff then (no comparison)
  printf 'screenshot %s\nm $3c0-$3ff\n' "$HDN.png" > "$HDN.ini"
  echo "b VBL = $LOOK :once :quiet :trace :file $HDN.ini" > "$HDN.cmd"
  env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy "$HATARI" "${HATARI_OPTS[@]}" --sound off --fast-forward on --conout 2 \
    --parse "$HDN.cmd" --run-vbls $((LOOK+5)) --auto 'C:\OPENT.PRG' > "$HDN.log" 2>&1
  grep -A4 "^0*3c0\|^000003c0\|3c0:" "$HDN.log" | head; exit 0
fi
env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy "$HATARI" "${HATARI_OPTS[@]}" --sound off --fast-forward on --conout 2 \
  --run-vbls "${VBL:-30000}" --auto 'C:\OPENT.PRG' > "$HDN.log" 2>&1 &
H=$!                                                  # (this Hatari only : stopped once OPENT.OUT is there and no longer grows)
while kill -0 $H 2>/dev/null; do
  sleep 2
  [ -s "$HDN/OPENT.OUT" ] && { sleep 2; kill $H 2>/dev/null; break; }
done
wait $H 2>/dev/null
[ -s "$HDN/OPENT.OUT" ] || { echo "no OPENT.OUT (log : $HDN.log)"; exit 1; }
$PY tools-py/wc/opening.py compare "$HDN/OPENT.OUT"
